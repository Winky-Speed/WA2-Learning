cmake_minimum_required(VERSION 3.20)
project(WA2Learning LANGUAGES NONE)
if(NOT WIN32 OR NOT CMAKE_GENERATOR STREQUAL "Ninja")
  message(FATAL_ERROR "Use Windows and -G Ninja.")
endif()
if(NOT Python3_EXECUTABLE)
  find_package(Python3 3.12 REQUIRED COMPONENTS Interpreter)
endif()

# Explicit targets for now. The existing build.py remains the full build.
set(wa2_python "${Python3_EXECUTABLE}" -B -X utf8 -m)
include(cmake/Engine.cmake)
include(cmake/Installer.cmake)
