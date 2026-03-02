#include "../../include/xa_revosdk_ugv/protocol.h"
#include <cstring>
#include <cstdint>
#include <vector>
#include <string>

namespace xa_revosdk_ugv {

// CRC16-CCITT标准算法
uint16_t Protocol::calculateCRC16(const uint8_t* data, size_t length) {
    uint16_t crc = 0xFFFF;
    
    for (size_t i = 0; i < length; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for (int j = 0; j < 8; j++) {
            if (crc & 0x8000) {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
        }
    }
    
    return crc;
}

void Protocol::buildHeader(MessageHeader& header, MessageType type, Command cmd, 
                          uint32_t id, uint32_t dataLength) {
    header.magic = MAGIC;
    header.crc16 = 0;  // 稍后填充
    header.length = sizeof(MessageHeader) + dataLength;
    header.id = id;
    header.version = 1;
    header.type = static_cast<uint8_t>(type);
    header.cmd = static_cast<uint16_t>(cmd);
}

void Protocol::encodeString(std::vector<uint8_t>& buffer, const std::string& str) {
    uint32_t len = static_cast<uint32_t>(str.length());
    buffer.insert(buffer.end(), reinterpret_cast<uint8_t*>(&len), 
                  reinterpret_cast<uint8_t*>(&len) + sizeof(uint32_t));
    buffer.insert(buffer.end(), str.begin(), str.end());
}

bool Protocol::decodeString(const uint8_t* data, size_t& offset, size_t totalSize, 
                           std::string& str) {
    if (offset + sizeof(uint32_t) > totalSize) {
        return false;
    }
    
    uint32_t len;
    std::memcpy(&len, data + offset, sizeof(uint32_t));
    offset += sizeof(uint32_t);
    
    if (offset + len > totalSize) {
        return false;
    }
    
    str.assign(reinterpret_cast<const char*>(data + offset), len);
    offset += len;
    
    return true;
}

std::vector<uint8_t> Protocol::encodeRequest(Command cmd, uint32_t id, 
                                            const std::vector<uint8_t>& payload) {
    std::vector<uint8_t> message;
    MessageHeader header;
    
    buildHeader(header, MessageType::REQUEST, cmd, id, payload.size());
    
    // 先添加消息头（除CRC外）
    message.resize(sizeof(MessageHeader) + payload.size());
    std::memcpy(message.data(), &header, sizeof(MessageHeader));
    
    // 添加消息体
    if (!payload.empty()) {
        std::memcpy(message.data() + sizeof(MessageHeader), payload.data(), payload.size());
    }
    
    // 计算CRC（从length到data结束）
    uint16_t crc = calculateCRC16(message.data() + 4, message.size() - 4);
    std::memcpy(message.data() + 2, &crc, sizeof(uint16_t));
    
    return message;
}

std::vector<uint8_t> Protocol::encodeSubscribe(Command cmd, uint32_t id, 
                                              const std::vector<uint8_t>& payload) {
    std::vector<uint8_t> message;
    MessageHeader header;
    
    buildHeader(header, MessageType::SUBSCRIBE, cmd, id, payload.size());
    
    message.resize(sizeof(MessageHeader) + payload.size());
    std::memcpy(message.data(), &header, sizeof(MessageHeader));
    
    if (!payload.empty()) {
        std::memcpy(message.data() + sizeof(MessageHeader), payload.data(), payload.size());
    }
    
    uint16_t crc = calculateCRC16(message.data() + 4, message.size() - 4);
    std::memcpy(message.data() + 2, &crc, sizeof(uint16_t));
    
    return message;
}

std::vector<uint8_t> Protocol::encodeMessage(Command cmd, uint32_t id, 
                                            const std::vector<uint8_t>& payload) {
    std::vector<uint8_t> message;
    MessageHeader header;
    
    buildHeader(header, MessageType::MESSAGE, cmd, id, payload.size());
    
    message.resize(sizeof(MessageHeader) + payload.size());
    std::memcpy(message.data(), &header, sizeof(MessageHeader));
    
    if (!payload.empty()) {
        std::memcpy(message.data() + sizeof(MessageHeader), payload.data(), payload.size());
    }
    
    uint16_t crc = calculateCRC16(message.data() + 4, message.size() - 4);
    std::memcpy(message.data() + 2, &crc, sizeof(uint16_t));
    
    return message;
}

bool Protocol::parseHeader(const uint8_t* data, size_t length, MessageHeader& header) {
    if (length < sizeof(MessageHeader)) {
        return false;
    }
    
    std::memcpy(&header, data, sizeof(MessageHeader));
    
    if (header.magic != MAGIC) {
        return false;
    }
    
    return true;
}

bool Protocol::verifyMessage(const uint8_t* data, size_t length) {
    if (length < sizeof(MessageHeader)) {
        return false;
    }
    
    MessageHeader header;
    std::memcpy(&header, data, sizeof(MessageHeader));
    
    if (header.magic != MAGIC) {
        return false;
    }
    
    if (header.length != length) {
        return false;
    }
    
    // 验证CRC
    uint16_t calculated_crc = calculateCRC16(data + 4, length - 4);
    if (calculated_crc != header.crc16) {
        return false;
    }
    
    return true;
}

const uint8_t* Protocol::getPayload(const uint8_t* data) {
    return data + sizeof(MessageHeader);
}

size_t Protocol::getPayloadLength(const MessageHeader& header) {
    return header.length - sizeof(MessageHeader);
}

} // namespace xa_revosdk_ugv