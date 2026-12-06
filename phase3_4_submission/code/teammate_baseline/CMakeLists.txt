cmake_minimum_required(VERSION 3.8)
project(CPFA-ARGoS)

# Verbose output can be enabled with cmake --log-level=VERBOSE if needed.
# Keep the default quiet so experiment builds are easier to read.

# -----------------------------------------------------------------------------
# Git identity baked into the controller (used in optional results filenames)
# -----------------------------------------------------------------------------
execute_process(
  COMMAND git rev-parse --abbrev-ref HEAD
  WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
  OUTPUT_VARIABLE GIT_BRANCH
  OUTPUT_STRIP_TRAILING_WHITESPACE
  ERROR_QUIET
)

execute_process(
  COMMAND git rev-parse --short HEAD
  WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
  OUTPUT_VARIABLE GIT_COMMIT_HASH
  OUTPUT_STRIP_TRAILING_WHITESPACE
  ERROR_QUIET
)

if(NOT GIT_BRANCH)
  set(GIT_BRANCH "unknown")
endif()
if(NOT GIT_COMMIT_HASH)
  set(GIT_COMMIT_HASH "unknown")
endif()

add_definitions("-DGIT_COMMIT_HASH=\"${GIT_COMMIT_HASH}\"")
add_definitions("-DGIT_BRANCH=\"${GIT_BRANCH}\"")

# Modern ARGoS (3.0.0-beta59) is C++17. Do not force -std=c++0x; that flag
# used to overwrite CMAKE_CXX_FLAGS and break the build on current GCC.
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Deactivate RPATH for MacOSX.
if(APPLE)
  set(CMAKE_MACOSX_RPATH 0)
endif()

# Locate ARGoS. Official packages install ARGoSConfig.cmake here:
#   /usr/local/share/argos3/cmake
# which is not always on CMake's default search path.
if(NOT ARGoS_DIR AND EXISTS "/usr/local/share/argos3/cmake/ARGoSConfig.cmake")
  set(ARGoS_DIR "/usr/local/share/argos3/cmake")
endif()

find_package(ARGoS REQUIRED)
include_directories(${CMAKE_SOURCE_DIR} ${ARGOS_INCLUDE_DIRS} source)
link_directories(${ARGOS_LIBRARY_DIR})

# Descend into the source code directory and build the CPFA libraries.
# This is all that's needed to run experiments (the GA evolver is optional).
add_subdirectory(source)

# Only build the evolver program if selected. Off by default because it
# requires MPI, which is not needed for Phase 3 experiment runs.
if(BUILD_EVOLVER)
  find_package(MPI REQUIRED)
  include_directories(${MPI_INCLUDE_PATH})
  find_package(Boost REQUIRED COMPONENTS system filesystem)
  include_directories(${Boost_INCLUDE_DIRS})
  add_executable(cpfa_evolver source/evolver.cpp)
  target_link_libraries(cpfa_evolver
    CPFA_controller
    CPFA_loop_functions
    GA-MPI
    ${MPI_LIBRARIES}
    ${Boost_LIBRARIES}
    argos3core_simulator
  )
endif()
