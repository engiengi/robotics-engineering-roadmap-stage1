# IMU 기록

| 파일 | 동작 | 수신 메시지 |
|---|---|---|
| `yaw_imu.jsonl` | 정지 → 180° 회전 → 정지 | 300개 |
| `roll_imu.jsonl` | 정지 → Roll 10° 기울기 → 유지 | 300개 |

각 행의 `message.header.stamp`는 센서 시각입니다. `estimate_orientation.py`는 가속도·각속도로 자세를 추정하고, 기록의 orientation은 비교에만 사용합니다.

`bias_experiment.py`, `filter_experiment.py`, `compare_orientation.py`는 원본 기록에 설정한 편향·노이즈를 소프트웨어로 더해 비교합니다. 실행 방법과 그래프 읽기는 [매뉴얼 3-4](../../매뉴얼.md#practice-4)와 [선택 IMU 기록 분석](../../매뉴얼.md#advanced)을 따릅니다.
