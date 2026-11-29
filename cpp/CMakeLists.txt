cmake_minimum_required(VERSION 3.15)
project(sakura_bonsai_cpp CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include_directories(include)

add_executable(sakura-bonsai
    src/main.cpp
    src/sakura_bonsai.cpp
)

target_include_directories(sakura-bonsai PRIVATE include)
