# Builds the three plugins into plugins/*/64/, where X-Plane looks for them:
#   cmake -B build && cmake --build build
# Downloads the X-Plane SDK, the OpenAL headers and what the rain needs the first time. To use an SDK you have: -DFETCHCONTENT_SOURCE_DIR_XPSDK=/path/to/SDK
# Windows needs MinGW-w64 (not Visual Studio): add -G "MinGW Makefiles"
# Windows from Linux: add -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc
cmake_minimum_required(VERSION 3.20)
set(CMAKE_OSX_ARCHITECTURES "x86_64;arm64" CACHE STRING "Mac chips to build for")
set(CMAKE_OSX_DEPLOYMENT_TARGET 10.13 CACHE STRING "Oldest macOS")
project(DenzyPlane2 C)
if(MSVC)
    message(FATAL_ERROR "Visual Studio cannot build these, use MinGW-w64: cmake -B build -G \"MinGW Makefiles\"")
endif()
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release)
endif()

include(FetchContent)
if(POLICY CMP0135)
    cmake_policy(SET CMP0135 NEW)
endif()
# SOURCE_SUBDIR: only the files are wanted, not their own builds
FetchContent_Declare(xpsdk SOURCE_SUBDIR none
    URL https://developer.x-plane.com/wp-content/plugins/code-sample-generation/sdk_zip_files/XPSDK303.zip
    URL_HASH SHA256=11a550dc553876d8c0b7187ae2e1c7e9fee5909dce6d8469720cad51e5bcb7ff)
FetchContent_Declare(openal SOURCE_SUBDIR none
    URL https://github.com/kcat/openal-soft/archive/refs/tags/1.24.3.tar.gz
    URL_HASH SHA256=7e1fecdeb45e7f78722b776c5cf30bd33934b961d7fd2a11e0494e064cc631ce)
FetchContent_Declare(librain SOURCE_SUBDIR none
    URL https://codeload.github.com/skiselkov/librain/tar.gz/cbc42ef47bb412e522de067b1ea4000e2de97cf6
    URL_HASH SHA256=c34aabdc392f184850567c7c0d9a6304aa56b662bc70e9daac10ce9d78d7988e DOWNLOAD_NAME librain.tar.gz)
FetchContent_Declare(glew SOURCE_SUBDIR none
    URL https://github.com/nigels-com/glew/releases/download/glew-2.2.0/glew-2.2.0.tgz
    URL_HASH SHA256=d4fc82893cfb00109578d0a1a2337fb8ca335b3ceccf97b97e5cc7f08e4353e1)
FetchContent_Declare(cglm SOURCE_SUBDIR none
    URL https://github.com/recp/cglm/archive/refs/tags/v0.9.4.tar.gz
    URL_HASH SHA256=101376d9f5db7139a54db35ccc439e40b679bc2efb756d3469d39ee38e69c41b)
FetchContent_MakeAvailable(xpsdk openal librain glew cglm)
find_path(XPLM_DIR XPLMPlugin.h PATHS ${xpsdk_SOURCE_DIR}/CHeaders/XPLM ${xpsdk_SOURCE_DIR}/SDK/CHeaders/XPLM NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)

if(WIN32)
    set(OS_NAME win)
    set(OS_DEFS IBM=1 LIN=0 APL=0)
elseif(APPLE)
    set(OS_NAME mac)
    set(OS_DEFS IBM=0 LIN=0 APL=1 GL_SILENCE_DEPRECATION)
else()
    set(OS_NAME lin)
    set(OS_DEFS IBM=0 LIN=1 APL=0)
endif()
set(CMAKE_THREAD_PREFER_PTHREAD ON)
set(THREADS_PREFER_PTHREAD_FLAG ON)
find_package(Threads REQUIRED)
if(APPLE)
    find_library(GL_LIB OpenGL REQUIRED)
elseif(WIN32)
    set(GL_LIB opengl32)
else()
    set(GL_LIB GL)
endif()

function(common target)
    set_target_properties(${target} PROPERTIES C_STANDARD 11 C_EXTENSIONS ON)
    target_compile_definitions(${target} PRIVATE ${OS_DEFS} XPLM200 XPLM210 XPLM300 XPLM301 XPLM_DEPRECATED)
    target_compile_options(${target} PRIVATE -Wall -Wextra $<$<C_COMPILER_ID:GNU>:-Wno-format-truncation>)
    target_include_directories(${target} SYSTEM PRIVATE ${XPLM_DIR})
    if(WIN32)
        target_link_options(${target} PRIVATE -static)      # no MinGW DLLs needed next to the plugin
    elseif(NOT APPLE)
        target_link_libraries(${target} PRIVATE m)
    endif()
endfunction()

function(plugin name source)
    add_library(${name} MODULE ${source})
    common(${name})
    set_target_properties(${name} PROPERTIES PREFIX "" OUTPUT_NAME ${OS_NAME} SUFFIX .xpl C_VISIBILITY_PRESET hidden
        LIBRARY_OUTPUT_DIRECTORY $<1:${CMAKE_SOURCE_DIR}/plugins/${name}/64>)
    if(WIN32)
        target_link_libraries(${name} PRIVATE ${XPLM_DIR}/../../Libraries/Win/XPLM_64.lib)
    elseif(APPLE)
        target_link_options(${name} PRIVATE -undefined dynamic_lookup)       # X-Plane has the functions
    endif()
endfunction()

plugin(DenzySound plugins/DenzySound/src/denzysound.c)
target_include_directories(DenzySound SYSTEM PRIVATE ${openal_SOURCE_DIR}/include)
target_link_libraries(DenzySound PRIVATE Threads::Threads ${CMAKE_DL_LIBS})

set(FONT ${CMAKE_SOURCE_DIR}/plugins/DenzyTablet/src/font.bin)
plugin(DenzyTablet plugins/DenzyTablet/src/denzytablet.c)
target_link_libraries(DenzyTablet PRIVATE ${GL_LIB})

# rain on the glass: librain (plugins/DenzyRain/LICENSES.txt)
file(GLOB ACF plugins/DenzyRain/src/libacfutils/*.c)
set(THEIRS ${ACF} ${librain_SOURCE_DIR}/src/librain.c ${librain_SOURCE_DIR}/src/obj8.c ${glew_SOURCE_DIR}/src/glew.c)
plugin(DenzyRain plugins/DenzyRain/src/denzyrain.c)
target_sources(DenzyRain PRIVATE ${THEIRS})
set_source_files_properties(${THEIRS} PROPERTIES COMPILE_OPTIONS -w)
target_compile_definitions(DenzyRain PRIVATE XPLM302 GLEW_STATIC GLEW_NO_GLU _GNU_SOURCE LIBACFUTILS_VERSION="22185d6")
target_include_directories(DenzyRain SYSTEM PRIVATE plugins/DenzyRain/src/libacfutils ${librain_SOURCE_DIR}/src ${glew_SOURCE_DIR}/include ${cglm_SOURCE_DIR}/include)
target_link_libraries(DenzyRain PRIVATE ${GL_LIB} Threads::Threads)
if(WIN32)
    target_compile_definitions(DenzyRain PRIVATE _WIN32_WINNT=0x0600 UNICODE _UNICODE)
    target_link_libraries(DenzyRain PRIVATE dbghelp psapi)
endif()

# ctest --test-dir build: tries the tablet without X-Plane
enable_testing()
add_executable(tablet_test plugins/DenzyTablet/src/test.c)
common(tablet_test)
target_link_libraries(tablet_test PRIVATE ${GL_LIB})
if(WIN32)
    target_compile_definitions(tablet_test PRIVATE XPLM=1)
endif()
foreach(t DenzyTablet tablet_test)
    target_compile_definitions(${t} PRIVATE "FONT_BIN=\"${FONT}\"")
endforeach()
set_source_files_properties(plugins/DenzyTablet/src/denzytablet.c plugins/DenzyTablet/src/test.c PROPERTIES OBJECT_DEPENDS "${FONT}")
add_test(NAME tablet COMMAND tablet_test ${CMAKE_BINARY_DIR} WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}/plugins/DenzyTablet/src)
