# 11강 시스템 구조

`pick_lift_demo.py`가 상자 위 접근·하강·들기·이동·내려놓기·후퇴의 여섯 팔 목표를 순서대로 요청합니다. 각 목표는 IK, 충돌 검사, 궤적 계획, 실행을 거칩니다.

```mermaid
flowchart LR
  Task[집기 작업 순서] --> MoveIt[MoveIt: IK와 경로 계획]
  MoveIt -->|ExecuteTrajectory| Execution[MoveIt 실행 관리]
  Execution -->|FollowJointTrajectory| Control[ros2_control]
  Control -->|/joint_command| Arm[Isaac 팔 관절 제어]
  Task -->|/gripper_command| Grip[Isaac 손가락 제어]
  Arm --> Physics[접촉·마찰·중력 계산]
  Grip --> Physics
  Physics -->|/joint_states| MoveIt
  Physics --> Camera[손목 카메라]
  Camera -->|Image / CameraInfo| Viewer[ROS 영상 수신]
  Physics --> Record[물리 상태 기록]
  Control --> Record
```

Isaac의 `/joint_states`가 팔 7개 관절과 손가락 2개 관절의 실제 상태를 발행합니다. 팔은 rad, 손가락은 m 단위입니다. 손가락은 팔용 MoveIt 궤적에 포함하지 않고 별도 토픽으로 제어합니다.

빨간 상자는 자유롭게 움직이는 강체입니다. 손가락의 접촉과 마찰로 들어 올립니다. MoveIt에 상자를 `AttachedCollisionObject`로 등록하는 것은 집은 물체까지 충돌 검사에 포함하기 위한 계획 모델입니다. 시뮬레이터에 물리 고정 조인트를 만드는 작업과는 다릅니다.

작업대·빨간 상자·파란 상자·노란 장애물의 크기와 위치를 Planning Scene에 명시적으로 등록합니다. 잡는 동안에는 빨간 상자와 손가락·손의 접촉을 허용합니다. 내려놓은 뒤에는 상자의 현재 위치로 계획 장면을 갱신합니다.

`--pick-lift` 작업셀의 카메라는 `panda_hand` 기준 위치 `[0.055, 0, 0.04]`m, ROS optical 기준 Y축 -35°로 장착합니다. MoveIt을 `L11_PICK_LIFT=1`로 실행하면 같은 TF가 적용됩니다. USD 카메라의 -Z 전방/+Y 상방과 ROS optical의 +Z 전방/+Y 하방은 X축 180° 회전으로 맞춥니다.

토픽·프레임 이름은 [topic_map.yaml](../config/topic_map.yaml)을 참고합니다. 기본 `joint_command_demo.py`와 MoveIt은 `/joint_command`를 공유하므로 동시에 실행하지 않습니다. 12강에서 사용하는 기본 작업셀은 `--pick-lift` 없이 실행합니다.
