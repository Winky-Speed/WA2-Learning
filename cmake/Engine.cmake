add_custom_target(font_assets
  COMMAND ${wa2_python} src.engine.compiler fonts
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}" VERBATIM)

foreach(edition IN ITEMS refined ckgal ultimate)
  foreach(step IN ITEMS engine hotkeys layout)
    add_custom_target(${step}_${edition}
      COMMAND ${wa2_python} src.engine.compiler ${step} ${edition}
      WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}" VERBATIM)
  endforeach()
  add_dependencies(engine_${edition} font_assets)
  add_dependencies(layout_${edition} font_assets)
endforeach()

add_custom_target(engine ALL)
add_dependencies(engine engine_refined engine_ckgal engine_ultimate)
add_custom_target(test_hotkeys)
add_dependencies(test_hotkeys hotkeys_refined hotkeys_ckgal hotkeys_ultimate)
add_custom_target(test_layout)
add_dependencies(test_layout layout_refined layout_ckgal layout_ultimate)
