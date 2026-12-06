cmake_minimum_required(VERSION 3.8)
project(aura_yahboom_description)

find_package(ament_cmake REQUIRED)

install(DIRECTORY urdf launch rviz DESTINATION share/${PROJECT_NAME})
# Yahboom's meshes stay unchanged in vendor/ (D15); the package installs them from there.
set(VENDOR_MESHES ${CMAKE_CURRENT_SOURCE_DIR}/../../../yahboom/vendor/yahboomcar_ws/src/yahboomcar_description/meshes)
foreach(m base_link zq_Link yq_Link zh_Link yh_Link imu_Link radar_Link jq1_Link jq2_Link)
  install(FILES ${VENDOR_MESHES}/${m}.STL DESTINATION share/${PROJECT_NAME}/meshes)
endforeach()

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # no license chosen yet, so no copyright headers to check; no C++ in this package
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
