if(NOT DEFINED PATCHELF_EXECUTABLE OR NOT DEFINED TARGET_FILE OR NOT DEFINED TARGET_SONAME)
    message(FATAL_ERROR "PATCHELF_EXECUTABLE, TARGET_FILE, and TARGET_SONAME are required")
endif()

execute_process(
    COMMAND "${PATCHELF_EXECUTABLE}" --print-needed "${TARGET_FILE}"
    RESULT_VARIABLE PRINT_RESULT
    OUTPUT_VARIABLE NEEDED_LIBRARIES
    ERROR_VARIABLE PRINT_ERROR
)
if(NOT PRINT_RESULT EQUAL 0)
    message(FATAL_ERROR "Failed to inspect ${TARGET_FILE}: ${PRINT_ERROR}")
endif()

string(REPLACE "\n" ";" NEEDED_LIBRARIES "${NEEDED_LIBRARIES}")
foreach(NEEDED_LIBRARY IN LISTS NEEDED_LIBRARIES)
    if(NEEDED_LIBRARY STREQUAL "libsqlite3.so")
        execute_process(
            COMMAND "${PATCHELF_EXECUTABLE}" --replace-needed libsqlite3.so "${TARGET_SONAME}" "${TARGET_FILE}"
            RESULT_VARIABLE REPLACE_RESULT
            ERROR_VARIABLE REPLACE_ERROR
        )
        if(NOT REPLACE_RESULT EQUAL 0)
            message(FATAL_ERROR "Failed to replace libsqlite3.so in ${TARGET_FILE}: ${REPLACE_ERROR}")
        endif()
        message(STATUS "Updated SQLite dependency to ${TARGET_SONAME} in ${TARGET_FILE}")
        return()
    endif()
endforeach()

message(STATUS "No libsqlite3.so dependency found in ${TARGET_FILE}; leaving dependencies unchanged")
