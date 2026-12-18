# 노드·메시지·좌표계

```mermaid
flowchart LR
  A[Isaac Franka + Wrist Camera] -->|RGB / Depth / CameraInfo| B[ROS exact-stamp join]
  A -->|JointState + Clock| T[robot_state_publisher / TF]
  B --> C[AI worker: YOLO / Grounding DINO]
  C -->|original pixel boxes| D[valid Depth median + K]
  D -->|Camera XYZ| E[TF at image capture stamp]
  T --> E
  E -->|Base XYZ| F[RViz markers / colored cloud / logs]
```

AI는 ROS Python과 의존성을 분리한 프로세스다. ROS 노드는 최대 한 프레임을 worker에 제출하고, 대기 중 새 입력은 최신 정확 정합 쌍으로 유지한다. 요청·응답은 `runtime/inference/`의 atomic JSON과 이미지로 교환한다. 동시에 여러 vision client를 실행하지 않는다.

## 토픽

| 토픽 | 타입 | 의미 |
|---|---|---|
| /wrist_camera/image_raw | sensor_msgs/Image | rgb8, 640×480, step 1920 |
| /wrist_camera/depth | sensor_msgs/Image | 32FC1, 640×480, step 2560, m 단위 광학축 Z |
| /wrist_camera/camera_info | sensor_msgs/CameraInfo | K=[480,0,320;0,480,240;0,0,1], D=0 |
| /external_camera/image_raw | sensor_msgs/Image | 외부 고정 카메라 RGB |
| /joint_states | sensor_msgs/JointState | 실제 시뮬레이션 관절 상태 |
| /clock | rosgraph_msgs/Clock | 시뮬레이션 시간 |
| /tf, /tf_static | tf2_msgs/TFMessage | 로봇·손목·광학 프레임 |
| /vision/detections | vision_msgs/Detection2DArray | 원본 RGB 좌표의 Box·label·score·원본 stamp |
| /vision/point_camera | geometry_msgs/PointStamped | 대표 표면점, optical frame |
| /vision/point_base | geometry_msgs/PointStamped | 같은 점, panda_link0 |
| /vision/markers | visualization_msgs/MarkerArray | RViz 표면점·label |
| /vision/cloud | sensor_msgs/PointCloud2 | 정합 RGB-D에서 만든 실제 색상 점군 |

입력 QoS는 sensor data(best effort, volatile). RGB와 Depth의 stamp_ns가 정확히 같은 경우에만 사용한다. 해상도·프레임·encoding·D도 검사한다. CameraInfo는 실행 중 K가 고정된다는 전제로 최근 메시지를 사용한다. 렌즈·해상도를 바꿀 때 수신기를 종료하고 다시 시작해야 한다. 동적으로 K가 바뀌는 센서의 보편적 정합 구현은 아니다.

## 프레임과 단위

`world → panda_link0 → ... → panda_hand → wrist_camera_optical_frame`. 광학 프레임은 ROS REP-103의 x 오른쪽, y 아래, z 전방. 손목 mount는 hand에서 `[0.055, 0, 0.04] m`, optical 회전은 hand 기준 identity. USD 카메라는 -Z를 보기 때문에 Rx(π)로 장착한다. USD 카메라 transform을 그대로 ROS optical TF로 읽으면 안 된다.

Depth helper의 `depth` 출력을 설치된 구현에서 확인했다. 사용 annotator는 DistanceToImagePlane이므로 Euclidean range가 아닌 광학축 Z(m)다. 같은 render product에서 RGB/Depth/CameraInfo를 발행한다. 0/NaN/Inf/범위 밖 깊이는 목표점으로 만들지 않는다. Box 중심 주변 3×3 유효 깊이 중앙값을 사용하며 충분한 값이 없으면 해당 검출에 error를 기록한다.

`X=(u-cx)Z/fx`, `Y=(v-cy)Z/fy`. 픽셀은 원본 RGB 기준이며 letterbox padding/scale을 먼저 되돌린다. Ultralytics와 Transformers의 원본 좌표 복원 API 출력을 다시 중복 변환하지 않는다. 별도 전처리 데모는 수동 복원 함수를 검증한다.

tf2 lookup은 `Time(nanoseconds=image_stamp)`를 사용한다. 최신 TF로 대체하지 않으며 조회 실패는 오류로 남기고 다음 프레임으로 진행한다. 시작 직후 TF buffer가 아직 없을 때 일부 결과가 생략될 수 있다. PointStamped와 Detection2DArray 모두 촬영 stamp를 보존한다.

## 카메라·작업셀

기본 렌즈 f=18 mm, horizontal aperture=24 mm, vertical=18 mm, 640×480, 수평 FOV=67.38°. 물리 60 Hz, camera skip 3 → 목표 15 Hz(시뮬레이션 시간). 실제 벽시계 처리 FPS는 하드웨어 부하에 따라 낮다.

OpenUSD 카메라의 focalLength/aperture는 stage unit의 1/10 단위다. metersPerUnit=1에서 18 mm는 raw 0.18, 24 mm는 raw 0.24다. `scene_setup.mm_to_usd`가 변환한다. 초기 raw 18을 mm로 해석했던 자료는 보관소에 분리했다.

컵 `[.49,.09,.002]`, 병 `[.30,.02,.037]`, 빨간 블록 원점 `[.52,-.12,.025]`, 2 cm 부품 `[.42,.015,.01]`(m). 빨간 블록 윗면 z=.05 m. 외부 카메라 eye `[1.1,.85,.95]`, target `[.4,0,.06]`. 기본 light intensity=600. 설정과 실제 transform은 각 dataset의 scene_state.json에 보존한다.

## 시간 측정

벤치마크는 같은 PNG에 대해 각 모델 warm-up 3회, 측정 30회, 경계마다 CUDA synchronize를 수행했다. 시뮬레이터를 멈춘 모델 프로세스의 전처리·추론·후처리·전체 시간을 저장했다. `1000/평균 전체 ms`는 모델 처리량이다.

통합 실행의 `ros_receive_to_result_ms`는 ROS 수신 이후 대기·파일 교환·추론을 포함하는 벽시계 지연이다. `submission_to_result_ms`는 worker 제출 이후다. `simulation_result_age_s`는 시뮬레이션 시간 차이이며 벽시계 촬영 지연으로 해석하지 않는다. GPU peak allocated는 두 모델 가중치가 공존하는 PyTorch 프로세스 범위이고 Isaac의 GPU 사용량은 제외한다.
