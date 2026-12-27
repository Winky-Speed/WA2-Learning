# Packaging is intentionally isolated from game detection and subtitle generation.
add_custom_target(installer
  COMMAND ${wa2_python} src.installer.package
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}" VERBATIM)
foreach(edition IN ITEMS refined ckgal ultimate)
  add_custom_target(installer_${edition}
    COMMAND ${wa2_python} src.installer.package --edition ${edition}
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}" VERBATIM)
endforeach()
