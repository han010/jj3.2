/*
 * Revo SDK 键盘控制示例
 * 
 * 使用说明：
 * - W: 前进
 * - S: 后退
 * - A: 左转
 * - D: 右转
 * - 空格: 停止
 * - Q: 退出
 * - Ctrl+C: 中断退出
 */

// 使用相对路径包含SDK头文件
#include "../include/xa_revosdk_ugv/sdk.h"
#include <iostream>
#include <thread>
#include <chrono>
#include <atomic>
#include <mutex>
#include <csignal>

#ifdef _WIN32
#include <windows.h>
#include <conio.h>  // Windows特有，用于键盘输入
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
        // 设置控制台代码页为UTF-8
        SetConsoleOutputCP(CP_UTF8);
        SetConsoleCP(CP_UTF8);
        
        // 启用虚拟终端处理（支持ANSI转义序列）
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
    
    // 设置为非阻塞模式
    fcntl(STDIN_FILENO, F_SETFL, flags | O_NONBLOCK);
    
    FD_ZERO(&readfds);
    FD_SET(STDIN_FILENO, &readfds);
    
    timeout.tv_sec = 0;
    timeout.tv_usec = 0;
    
    int result = select(STDIN_FILENO + 1, &readfds, NULL, NULL, &timeout);
    
    // 恢复原来的模式
    fcntl(STDIN_FILENO, F_SETFL, flags);
    
    return result > 0;
}

// Linux下的getch实现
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

// 控制参数
const int16_t MAX_LINEAR_VELOCITY = 50;   // 最大线速度: 0.5 m/s
const int16_t MAX_ANGULAR_VELOCITY = 300;  // 最大角速度: 0.3 rad/s
const int16_t SPEED_STEP = 20;             // 速度步进

// 全局中断标志，用于信号处理
static std::atomic<bool> g_interrupted(false);

class KeyboardController {
public:
    KeyboardController() 
        : linearVelocity_(0)
        , angularVelocity_(0)
        , running_(true)
        , networkDisconnected_(false) {
    }
    
    bool initialize(const std::string& host, const std::string& clientName) {
        std::cout << "正在连接到无人车底盘: " << host << ":10151" << std::endl;
        
        // 设置断开连接回调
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
        sdk_.subscribePose(true, [](const xa_revosdk_ugv::PoseData& data) {
            // 可以在这里处理位姿数据
        });
        
        // 订阅电池数据
        sdk_.subscribeBattery(true, [](const xa_revosdk_ugv::BatteryData& data) {
            std::cout << "\r电池: " << (int)data.remaining_capacity << "%, "
                      << "功率: " << data.power << "W    " << std::flush;
        });
        
        std::cout << "正在获取控制权..." << std::endl;
        if (!sdk_.acquireControl()) {
            std::cerr << "获取控制权失败!" << std::endl;
            return false;
        }
        std::cout << "控制权获取成功!" << std::endl;
        
        // 解锁功能已移除
        
        return true;
    }
    
    void run() {
        printInstructions();
        
        // 设置终端为非阻塞模式（仅Linux）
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
            
            // 发送控制命令
            if (!networkDisconnected_.load()) {
                // 原子地读取速度值
                int16_t linear = linearVelocity_.load();
                int16_t angular = angularVelocity_.load();
                sdk_.sendControlCommand(linear, angular);
            }
            
            // 20Hz控制频率
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
        }
        
        // 恢复终端设置（仅Linux）
#ifndef _WIN32
        tcsetattr(STDIN_FILENO, TCSANOW, &oldt);
#endif
        
        // 如果是网络断开导致退出，提示用户
        if (networkDisconnected_.load()) {
            std::cout << "\n\n程序已因网络断开而退出" << std::endl;
        } else if (g_interrupted.load()) {
            std::cout << "\n\n检测到中断信号" << std::endl;
        }
    }
    
    void shutdown() {
        std::cout << "\n正在停止..." << std::endl;
        running_.store(false);
        // 如果网络已断开，不需要进行清理操作
        if (networkDisconnected_.load()) {
            std::cout << "网络已断开，跳过清理操作" << std::endl;
            return;
        }
        
        // 停止车辆
        sdk_.sendControlCommand(0, 0);
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
        
        // 上锁
        std::cout << "正在上锁..." << std::endl;
        sdk_.unlock(false);
        
        // 返还控制权
        std::cout << "正在返还控制权..." << std::endl;
        sdk_.releaseControl();
        
        // 取消订阅
        sdk_.subscribePose(false);
        sdk_.subscribeBattery(false);
        
        // 注销
        std::cout << "正在注销..." << std::endl;
        sdk_.unregisterClient();
        
        // 断开连接
        sdk_.disconnect();
        
        std::cout << "已安全退出" << std::endl;
    }
    
private:
    void printInstructions() {
        std::cout << "\n========== 键盘控制说明 ==========\n";
        std::cout << "  W - 前进\n";
        std::cout << "  S - 后退\n";
        std::cout << "  A - 左转\n";
        std::cout << "  D - 右转\n";
        std::cout << "  空格 - 停止\n";
        std::cout << "  Q - 退出\n";
        std::cout << "  Ctrl+C - 中断退出\n";
        std::cout << "==================================\n\n";
    }
    
    void onDisconnected(const std::string& reason) {
        std::cout << "\n\n" << "⚠️  网络连接断开: " << reason << std::endl;
        std::cout << "正在安全退出程序..." << std::endl;
        networkDisconnected_.store(true);
        running_.store(false);
    }
    
    void handleKey(char key) {
        switch (key) {
            case 'w':
            case 'W':
                linearVelocity_.store(MAX_LINEAR_VELOCITY);
                angularVelocity_.store(0);
                std::cout << "\r前进                    " << std::flush;
                break;
                
            case 's':
            case 'S':
                linearVelocity_.store(-MAX_LINEAR_VELOCITY);
                angularVelocity_.store(0);
                std::cout << "\r后退                    " << std::flush;
                break;
                
            case 'a':
            case 'A':
                linearVelocity_.store(0);
                angularVelocity_.store(-MAX_ANGULAR_VELOCITY);
                std::cout << "\r左转                    " << std::flush;
                break;
                
            case 'd':
            case 'D':
                linearVelocity_.store(0);
                angularVelocity_.store(MAX_ANGULAR_VELOCITY);
                std::cout << "\r右转                    " << std::flush;
                break;
                
            case ' ':
                linearVelocity_.store(0);
                angularVelocity_.store(0);
                std::cout << "\r停止                    " << std::flush;
                break;
                
            case 'q':
            case 'Q':
                running_.store(false);
                break;
        }
    }
    
private:
    xa_revosdk_ugv::RevoSDK sdk_;
    std::atomic<int16_t> linearVelocity_;   // 使用原子类型保证线程安全
    std::atomic<int16_t> angularVelocity_;  // 使用原子类型保证线程安全
    std::atomic<bool> running_;              // 使用原子类型保证线程安全
    std::atomic<bool> networkDisconnected_;  // 使用原子类型保证线程安全
};

// 信号处理函数
void signalHandler(int signal) {
    if (signal == SIGINT) {
        g_interrupted.store(true);
    }
}

int main(int argc, char* argv[]) {
    // 注册Ctrl+C信号处理器
    std::signal(SIGINT, signalHandler);
    
    std::string host = "192.168.234.1";  // 默认IP
    std::string clientName = "KeyboardController";
    
    if (argc > 1) {
        host = argv[1];
    }
    
    if (argc > 2) {
        clientName = argv[2];
    }
    
    KeyboardController controller;
    
    if (!controller.initialize(host, clientName)) {
        std::cerr << "初始化失败!" << std::endl;
        return 1;
    }
    
    controller.run();
    controller.shutdown();
    
    return 0;
}