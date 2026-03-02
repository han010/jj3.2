/*
 * Revo SDK 路径跟踪示例 - 基于纯跟踪算法 (Pure Pursuit)
 * 
 * 功能：
 * - 直线行走
 * - 曲线行走
 * - 不同曲率半径的圆形轨迹
 * 
 * 使用说明：
 * - 1: 5米直线
 * - 2: 10米直线
 * - 3: S形曲线
 * - 4: 正弦曲线
 * - 5: 小圆 (半径1米)
 * - 6: 中圆 (半径2米)
 * - 7: 大圆 (半径3米)
 * - Q: 退出
 * - Ctrl+C: 中断退出
 */

// Windows下防止min/max宏与std::numeric_limits冲突
#ifdef _WIN32
#define NOMINMAX
#endif

#include "../include/xa_revosdk_ugv/sdk.h"
#include <iostream>
#include <iomanip>
#include <thread>
#include <chrono>
#include <atomic>
#include <mutex>
#include <csignal>
#include <cmath>
#include <vector>
#include <limits>

// 定义M_PI常量（部分编译器可能不提供）
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#ifdef _WIN32
#include <windows.h>
#include <conio.h>
#else
#include <termios.h>
#include <unistd.h>
#include <fcntl.h>
#include <cstdio>
#include <sys/select.h>
#endif

// Windows下设置控制台编码为UTF-8
#ifdef _WIN32
class ConsoleInitializer {
public:
    ConsoleInitializer() {
        SetConsoleOutputCP(CP_UTF8);
        SetConsoleCP(CP_UTF8);
        
        HANDLE hOut = GetStdHandle(STD_OUTPUT_HANDLE);
        if (hOut != INVALID_HANDLE_VALUE) {
            DWORD dwMode = 0;
            if (GetConsoleMode(hOut, &dwMode)) {
                dwMode |= ENABLE_VIRTUAL_TERMINAL_PROCESSING;
                SetConsoleMode(hOut, dwMode);
            }
        }
    }
};
static ConsoleInitializer consoleInitializer;
#endif

#ifndef _WIN32
// Linux下的_kbhit实现
int kbhit() {
    fd_set readfds;
    struct timeval timeout;
    int flags = fcntl(STDIN_FILENO, F_GETFL, 0);
    
    fcntl(STDIN_FILENO, F_SETFL, flags | O_NONBLOCK);
    
    FD_ZERO(&readfds);
    FD_SET(STDIN_FILENO, &readfds);
    
    timeout.tv_sec = 0;
    timeout.tv_usec = 0;
    
    int result = select(STDIN_FILENO + 1, &readfds, NULL, NULL, &timeout);
    
    fcntl(STDIN_FILENO, F_SETFL, flags);
    
    return result > 0;
}

int getch() {
    struct termios oldt, newt;
    int ch;
    tcgetattr(STDIN_FILENO, &oldt);
    newt = oldt;
    newt.c_lflag &= ~(ICANON | ECHO);
    tcsetattr(STDIN_FILENO, TCSANOW, &newt);
    ch = getchar();
    tcsetattr(STDIN_FILENO, TCSANOW, &oldt);
    return ch;
}

#define _kbhit kbhit
#define _getch getch
#endif

// 全局中断标志
static std::atomic<bool> g_interrupted(false);

// 路径点结构
struct Waypoint {
    double x;  // 米
    double y;  // 米
    
    Waypoint(double x_ = 0.0, double y_ = 0.0) : x(x_), y(y_) {}
};

// 路径生成器
class PathGenerator {
public:
    // 生成直线路径
    static std::vector<Waypoint> generateStraightLine(double length, double step = 0.1) {
        std::vector<Waypoint> path;
        for (double x = 0; x <= length; x += step) {
            path.push_back(Waypoint(x, 0.0));
        }
        return path;
    }
    
    // 生成圆形路径
    static std::vector<Waypoint> generateCircle(double radius, double step = 0.1) {
        std::vector<Waypoint> path;
        double circumference = 2.0 * M_PI * radius;
        int num_points = static_cast<int>(circumference / step);
        
        for (int i = 0; i <= num_points; ++i) {
            double angle = 2.0 * M_PI * i / num_points;
            double x = radius * (1.0 - std::cos(angle));
            double y = radius * std::sin(angle);
            path.push_back(Waypoint(x, y));
        }
        return path;
    }
    
    // 生成S形曲线
    static std::vector<Waypoint> generateSCurve(double length = 6.0, double amplitude = 1.5, double step = 0.1) {
        std::vector<Waypoint> path;
        for (double x = 0; x <= length; x += step) {
            double y = amplitude * std::sin(M_PI * x / length);
            path.push_back(Waypoint(x, y));
        }
        return path;
    }
    
    // 生成正弦曲线
    static std::vector<Waypoint> generateSineCurve(double length = 8.0, double amplitude = 1.0, 
                                                    double frequency = 2.0, double step = 0.1) {
        std::vector<Waypoint> path;
        for (double x = 0; x <= length; x += step) {
            double y = amplitude * std::sin(2.0 * M_PI * frequency * x / length);
            path.push_back(Waypoint(x, y));
        }
        return path;
    }
};

// 纯跟踪控制器
class PurePursuitController {
public:
    PurePursuitController(double lookahead_distance = 0.8, double max_linear_vel = 0.5, 
                         double max_angular_vel = 0.5, double wheelbase = 0.4)
        : lookahead_distance_(lookahead_distance)
        , max_linear_vel_(max_linear_vel)
        , max_angular_vel_(max_angular_vel)
        , wheelbase_(wheelbase)
        , current_index_(0) {
    }
    
    void setPath(const std::vector<Waypoint>& path) {
        path_ = path;
        current_index_ = 0;
    }
    
    bool computeVelocityCommands(double x, double y, double yaw, 
                                double& linear_vel, double& angular_vel) {
        if (path_.empty()) {
            linear_vel = 0.0;
            angular_vel = 0.0;
            return false;
        }
        
        // 找到前视点
        int lookahead_idx = findLookaheadPoint(x, y);
        
        if (lookahead_idx < 0) {
            linear_vel = 0.0;
            angular_vel = 0.0;
            return false;
        }
        
        // 计算到前视点的向量
        double dx = path_[lookahead_idx].x - x;
        double dy = path_[lookahead_idx].y - y;
        
        // 转换到车体坐标系
        double cos_yaw = std::cos(yaw);
        double sin_yaw = std::sin(yaw);
        double local_x = cos_yaw * dx + sin_yaw * dy;
        double local_y = -sin_yaw * dx + cos_yaw * dy;
        
        // 计算曲率（纯跟踪算法）
        double ld_squared = local_x * local_x + local_y * local_y;
        double ld = std::sqrt(ld_squared);
        
        if (ld < 0.01) {
            linear_vel = 0.0;
            angular_vel = 0.0;
            return true;
        }
        
        // 曲率 k = 2 * y / ld^2
        double curvature = 2.0 * local_y / ld_squared;
        
        // 计算线速度和角速度
        linear_vel = max_linear_vel_;
        angular_vel = linear_vel * curvature;
        
        // 限制角速度
        if (std::abs(angular_vel) > max_angular_vel_) {
            angular_vel = (angular_vel > 0) ? max_angular_vel_ : -max_angular_vel_;
            // 根据最大角速度调整线速度
            if (std::abs(curvature) > 0.001) {
                linear_vel = std::abs(angular_vel / curvature);
            }
        }
        
        return true;
    }
    
    bool isPathComplete(double x, double y) {
        if (path_.empty()) return true;
        
        // 对于圆形路径，需要特殊处理
        const Waypoint& start = path_.front();
        const Waypoint& goal = path_.back();
        double dist_start_to_goal = std::sqrt(std::pow(start.x - goal.x, 2) + std::pow(start.y - goal.y, 2));
        if (dist_start_to_goal < 0.1) {  // 起点和终点重叠的情况
            // 检查是否完成了一整圈
            // 简单判断：如果已经走过足够多的路径点，且当前位置接近起点
            if (current_index_ > path_.size() * 0.9) {  // 已走过90%的路径点
                double dist_to_start = std::sqrt(std::pow(start.x - x, 2) + std::pow(start.y - y, 2));
                return dist_to_start < 0.1;  // 更严格的接近起点判断
            }
            return false;
        }
        
        // 对于非圆形路径，使用原来的判断
        
        double dist = std::sqrt(std::pow(goal.x - x, 2) + std::pow(goal.y - y, 2));
        return dist < 0.1;  // 10cm容差
    }
    
    double getProgress(double x, double y) {
        if (path_.empty()) return 100.0;
        
        findClosestPoint(x, y);
        return 100.0 * current_index_ / path_.size();
    }
    
private:
    int findClosestPoint(double x, double y) {
        // double min_dist = 1e100;  // 使用大数值代替 std::numeric_limits<double>::max()
        double min_dist = 0.1;
        int closest_idx = current_index_;
        
        // 从当前索引开始搜索，避免回退
        for (size_t i = current_index_; i < path_.size(); ++i) {
            double dist = std::sqrt(std::pow(path_[i].x - x, 2) + 
                                   std::pow(path_[i].y - y, 2));
            if (dist < min_dist) {
                min_dist = dist;
                closest_idx = i;
                break;  // 找到一个就行，避免找到后面更近的
            }
        }
        
        current_index_ = closest_idx;
        return closest_idx;
    }
    
    int findLookaheadPoint(double x, double y) {
        // 首先找到最近点
        int closest_idx = findClosestPoint(x, y);
        
        // 从最近点向前搜索前视点
        for (size_t i = closest_idx; i < path_.size(); ++i) {
            double dist = std::sqrt(std::pow(path_[i].x - x, 2) + 
                                   std::pow(path_[i].y - y, 2));
            if (dist >= lookahead_distance_) {
                return i;
            }
        }
        
        // 如果没找到，返回路径末端
        if (!path_.empty()) {
            return path_.size() - 1;
        }
        
        return -1;
    }
    
private:
    std::vector<Waypoint> path_;
    double lookahead_distance_;
    double max_linear_vel_;
    double max_angular_vel_;
    double wheelbase_;
    size_t current_index_;
};

// 路径跟踪控制器
class PathTrackingController {
public:
    PathTrackingController() 
        : running_(true)
        , tracking_(false)
        , networkDisconnected_(false)
        , x_(0.0)
        , y_(0.0)
        , yaw_(0.0) {
    }
    
    bool initialize(const std::string& host, const std::string& clientName) {
        std::cout << "正在连接到无人车底盘: " << host << ":10151" << std::endl;
        
        sdk_.setDisconnectCallback([this](const std::string& reason) {
            this->onDisconnected(reason);
        });
        
        if (!sdk_.connect(host)) {
            std::cerr << "连接失败!" << std::endl;
            return false;
        }
        std::cout << "连接成功!" << std::endl;
        
        std::cout << "正在注册客户端: " << clientName << std::endl;
        if (!sdk_.registerClient(clientName)) {
            std::cerr << "注册失败!" << std::endl;
            return false;
        }
        std::cout << "注册成功! Session ID: " << sdk_.getSessionId() << std::endl;
        
        // 订阅位姿数据
        sdk_.subscribePose(true, [this](const xa_revosdk_ugv::PoseData& data) {
            this->onPoseUpdate(data);
        });
        
        std::cout << "正在获取控制权..." << std::endl;
        if (!sdk_.acquireControl()) {
            std::cerr << "获取控制权失败!" << std::endl;
            return false;
        }
        std::cout << "控制权获取成功!" << std::endl;
        
        return true;
    }
    
    void run() {
        printMenu();
        
#ifndef _WIN32
        struct termios oldt, newt;
        tcgetattr(STDIN_FILENO, &oldt);
        newt = oldt;
        newt.c_lflag &= ~(ICANON | ECHO);
        tcsetattr(STDIN_FILENO, TCSANOW, &newt);
#endif
        
        while (running_.load() && !networkDisconnected_.load() && !g_interrupted.load()) {
            if (_kbhit()) {
                char key = _getch();
                handleKey(key);
            }
            
            // 如果正在跟踪路径
            if (tracking_.load() && !networkDisconnected_.load()) {
                updateControl();
            }
            
            // 20Hz控制频率
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
        }
        
#ifndef _WIN32
        tcsetattr(STDIN_FILENO, TCSANOW, &oldt);
#endif
        
        if (networkDisconnected_.load()) {
            std::cout << "\n\n程序已因网络断开而退出" << std::endl;
        } else if (g_interrupted.load()) {
            std::cout << "\n\n检测到中断信号" << std::endl;
        }
    }
    
    void shutdown() {
        std::cout << "\n正在停止..." << std::endl;
        running_.store(false);
        tracking_.store(false);
        
        if (networkDisconnected_.load()) {
            std::cout << "网络已断开，跳过清理操作" << std::endl;
            return;
        }
        
        sdk_.sendControlCommand(0, 0);
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
        
        std::cout << "正在返还控制权..." << std::endl;
        sdk_.releaseControl();
        
        sdk_.subscribePose(false);
        
        std::cout << "正在注销..." << std::endl;
        sdk_.unregisterClient();
        
        sdk_.disconnect();
        
        std::cout << "已安全退出" << std::endl;
    }
    
private:
    void printMenu() {
        std::cout << "\n========== 路径跟踪菜单 ==========\n";
        std::cout << "  直线路径:\n";
        std::cout << "    1 - 5米直线\n";
        std::cout << "    2 - 10米直线\n";
        std::cout << "  曲线路径:\n";
        std::cout << "    3 - S形曲线 (6米)\n";
        std::cout << "    4 - 正弦曲线 (8米)\n";
        std::cout << "  圆形路径:\n";
        std::cout << "    5 - 小圆 (半径1米)\n";
        std::cout << "    6 - 中圆 (半径2米)\n";
        std::cout << "    7 - 大圆 (半径3米)\n";
        std::cout << "  Q - 退出\n";
        std::cout << "  Ctrl+C - 中断退出\n";
        std::cout << "===================================\n\n";
    }
    
    void onDisconnected(const std::string& reason) {
        std::cout << "\n\n⚠️  网络连接断开: " << reason << std::endl;
        std::cout << "正在安全退出程序..." << std::endl;
        networkDisconnected_.store(true);
        running_.store(false);
        tracking_.store(false);
    }
    
    void onPoseUpdate(const xa_revosdk_ugv::PoseData& data) {
        std::lock_guard<std::mutex> lock(pose_mutex_);
        
        // 更新航向角
        yaw_ = data.getYawRad();
        
        // 使用轮速计算位置（简单的里程计）
        static double last_time = 0.0;
        double current_time = std::chrono::duration<double>(
            std::chrono::steady_clock::now().time_since_epoch()
        ).count();
        
        if (last_time > 0.0) {
            double dt = current_time - last_time;
            if (dt > 0.0 && dt < 0.5) {  // 限制dt防止异常值
                double v = data.getWheelLinearVelocityMs();
                double w = data.getWheelAngularVelocityRads();
                
                // 使用里程计模型更新位置
                if (std::abs(w) < 0.001) {
                    // 直线运动
                    x_ += v * std::cos(yaw_) * dt;
                    y_ += v * std::sin(yaw_) * dt;
                } else {
                    // 圆弧运动
                    double R = v / w;
                    double dtheta = w * dt;
                    x_ += R * (std::sin(yaw_ + dtheta) - std::sin(yaw_));
                    y_ += R * (-std::cos(yaw_ + dtheta) + std::cos(yaw_));
                }
            }
        }
        
        last_time = current_time;
    }
    
    void handleKey(char key) {
        switch (key) {
            case '1':
                startPath(PathGenerator::generateStraightLine(5.0), "5米直线");
                break;
            case '2':
                startPath(PathGenerator::generateStraightLine(10.0), "10米直线");
                break;
            case '3':
                startPath(PathGenerator::generateSCurve(), "S形曲线");
                break;
            case '4':
                startPath(PathGenerator::generateSineCurve(), "正弦曲线");
                break;
            case '5':
                startPath(PathGenerator::generateCircle(1.0), "小圆(r=1m)");
                break;
            case '6':
                startPath(PathGenerator::generateCircle(2.0), "中圆(r=2m)");
                break;
            case '7':
                startPath(PathGenerator::generateCircle(3.0), "大圆(r=3m)");
                break;
            case 'q':
            case 'Q':
                running_.store(false);
                tracking_.store(false);
                break;
        }
    }
    
    void startPath(const std::vector<Waypoint>& path, const std::string& name) {
        tracking_.store(false);
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        
        // 重置位置
        {
            std::lock_guard<std::mutex> lock(pose_mutex_);
            x_ = 0.0;
            y_ = 0.0;
            yaw_ = 0.0;
        }
        
        controller_.setPath(path);
        std::cout << "\n开始跟踪路径: " << name << " (路径点数: " << path.size() << ")" << std::endl;
        tracking_.store(true);
    }
    
    void updateControl() {
        double x, y, yaw;
        {
            std::lock_guard<std::mutex> lock(pose_mutex_);
            x = x_;
            y = y_;
            yaw = yaw_;
        }
        
        // 检查路径是否完成
        if (controller_.isPathComplete(x, y)) {
            sdk_.sendControlCommand(0, 0);
            tracking_.store(false);
            std::cout << "\n路径跟踪完成! 按数字键选择新路径或Q退出。" << std::endl;
            printMenu();
            return;
        }
        
        // 计算控制命令
        double linear_vel, angular_vel;
        if (controller_.computeVelocityCommands(x, y, yaw, linear_vel, angular_vel)) {
            // 转换为SDK需要的单位
            int16_t linear_cmd = static_cast<int16_t>(linear_vel * 100.0);   // m/s -> 1/100 m/s
            int16_t angular_cmd = static_cast<int16_t>(angular_vel * 1000.0); // rad/s -> 1/1000 rad/s
            
            sdk_.sendControlCommand(linear_cmd, angular_cmd);
            
            // 显示状态
            double progress = controller_.getProgress(x, y);
            std::cout << "\r进度: " << static_cast<int>(progress) << "% | "
                     << "位置: (" << std::fixed << std::setprecision(2) << x << ", " << y << ") | "
                     << "航向: " << std::setprecision(1) << (yaw * 180.0 / M_PI) << "° | "
                     << "速度: " << std::setprecision(2) << linear_vel << "m/s, " 
                     << angular_vel << "rad/s    " << std::flush;
        }
    }
    
private:
    xa_revosdk_ugv::RevoSDK sdk_;
    PurePursuitController controller_;
    
    std::atomic<bool> running_;
    std::atomic<bool> tracking_;
    std::atomic<bool> networkDisconnected_;
    
    std::mutex pose_mutex_;
    double x_;
    double y_;
    double yaw_;
};

// 信号处理函数
void signalHandler(int signal) {
    if (signal == SIGINT) {
        g_interrupted.store(true);
    }
}

int main(int argc, char* argv[]) {
    std::signal(SIGINT, signalHandler);
    
    std::string host = "192.168.234.1";
    std::string clientName = "PathTrackingController";
    
    if (argc > 1) {
        host = argv[1];
    }
    
    if (argc > 2) {
        clientName = argv[2];
    }
    
    PathTrackingController controller;
    
    if (!controller.initialize(host, clientName)) {
        std::cerr << "初始化失败!" << std::endl;
        return 1;
    }
    
    controller.run();
    controller.shutdown();
    
    return 0;
}
