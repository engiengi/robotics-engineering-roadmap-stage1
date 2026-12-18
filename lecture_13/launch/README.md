# 실행 진입점

13강은 `../scripts/session.sh`가 Isaac·Humble 컨테이너와 정지 TF를 함께 관리한다. `../scripts/run_all_cases.sh`가 실제 A/B/C 실행 진입점이다. 센서 Helper는 USD Action Graph로 구성하며 ROS launch에서 중복 생성하지 않는다.
