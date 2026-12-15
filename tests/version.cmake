execute_process(COMMAND "${AXC}" --version OUTPUT_VARIABLE result COMMAND_ERROR_IS_FATAL ANY)
if(NOT result MATCHES "axc .*LLVM 18")
  message(FATAL_ERROR "wrong version ${result}")
endif()
