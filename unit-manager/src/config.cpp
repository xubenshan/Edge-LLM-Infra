/*
 * SPDX-FileCopyrightText: 2024 M5Stack Technology CO LTD
 *
 * SPDX-License-Identifier: MIT
 */
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

#include "all.h"
#include "json.hpp"

void load_default_config()
{
    namespace fs = std::filesystem;
    std::vector<fs::path> candidates;
    std::error_code error;
    const fs::path executable = fs::read_symlink("/proc/self/exe", error);
    if (!error) {
        const auto directory = executable.parent_path();
        // Source build: unit-manager/build/unit_manager.
        candidates.push_back(directory / "../master_config.json");
        // Installed build: <prefix>/bin/unit_manager.
        candidates.push_back(directory / "../share/unit_manager/master_config.json");
    }
    candidates.push_back("master_config.json");
    candidates.push_back("unit-manager/master_config.json");
    candidates.push_back("../master_config.json");

    std::ifstream file;
    fs::path config_path;
    for (const auto &candidate : candidates) {
        file.open(candidate);
        if (file.is_open()) {
            config_path = candidate.lexically_normal();
            break;
        }
        file.clear();
    }
    if (!file.is_open()) {
        throw std::runtime_error("Cannot find master_config.json beside the build or in the installation share directory");
    }

    nlohmann::json config;
    try {
        file >> config;
    } catch (const std::exception &error) {
        throw std::runtime_error("Invalid JSON in " + config_path.string() + ": " + error.what());
    }
    if (!config.is_object()) {
        throw std::runtime_error("Config must be a JSON object: " + config_path.string());
    }
    for (const char *key : {"config_zmq_s_format", "config_zmq_c_format"}) {
        if (!config.contains(key) || !config.at(key).is_string() || config.at(key).get<std::string>().empty()) {
            throw std::runtime_error(std::string("Missing or invalid string config key: ") + key);
        }
    }
    for (const char *key : {"config_tcp_server", "config_zmq_min_port", "config_zmq_max_port"}) {
        if (!config.contains(key) || !config.at(key).is_number_integer() ||
            config.at(key) < 1 || config.at(key) > 65535) {
            throw std::runtime_error(std::string("Missing or invalid port config key: ") + key);
        }
    }
    if (config.at("config_zmq_min_port") >= config.at("config_zmq_max_port")) {
        throw std::runtime_error("config_zmq_min_port must be less than config_zmq_max_port");
    }
    for (auto it = config.begin(); it != config.end(); ++it) {
        if (it.value().is_number_integer()) {
            key_sql[it.key()] = it.value().get<int>();
        } else if (it.value().is_string()) {
            key_sql[it.key()] = it.value().get<std::string>();
        }
    }
    std::cout << "Loaded config: " << config_path << std::endl;
}
