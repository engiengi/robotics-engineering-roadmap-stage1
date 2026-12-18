[기본 실습과 결과 경로](../매뉴얼.md#finish)에서 현재 실행 흐름을 확인합니다. 아래는 제공된 데이터·참고 그림의 위치입니다.

# 13강 결과 파일 찾기

아래 경로는 `lecture_13` 기준입니다. 처음 받은 강의 폴더에 결과가 없어도 됩니다. 실습을 실행하면 만들어집니다.

| 위치 | 생기는 시점 | 열어서 볼 내용 |
|---|---|---|
| `results/<실험 이름>/summary.csv` | LiDAR 자동 수집 후 | 세 조건의 거리·점 수·측정 주기 |
| `results/<실험 이름>/<조건>/raw/` | LiDAR 수집 중 | 원본 메시지·배열·CDR |
| `results/<실험 이름>/<조건>/processed/` | LiDAR 수집 중 | XY 좌표, 점군 배열, 통계 |
| `results/<실험 이름>/figures/` | LiDAR 자동 수집 후 | 평면 스캔·3D 상자·비교표 그래프 |
| `scene/` | 1부 첫 준비 후 | 2부에서도 사용하는 로봇 자산 |
| `part2/results/<조건>/` | IMU 실험과 finish 후 | 자세 기록, 측정 CSV, 수신 메시지 |
| `part2/results/summary.json` | IMU finish 후 | 세 실험의 요약 |
| `part2/results/figures/` | IMU finish 후 | 가속도·각속도·적분각 그래프 |
| `part2/videos/` | IMU finish 후 | Yaw·Roll 동작과 센서 그래프 영상 |
| `part2/archive_runs/` | 다음 IMU start 시 | 이전 실행의 결과·캡처·영상·장면 |
| `part2/results/bias002/` 등 | 추가 바이어스 실험 후 | integration.csv와 summary.json |
| `part2/results/bias_comparison.png` | 추가 그래프 명령 후 | 원본·바이어스 추가·보정 비교 |

IMU의 `stop`만으로 그래프와 영상이 생성되지는 않습니다. 세 조건 완료 → `finish` → `stop` 순서를 사용합니다. 이전 실행의 결과를 찾을 때는 `archive_runs/<실행시각>/results`와 `videos`를 확인합니다.

`docs/images/`, `docs/videos/`는 매뉴얼의 비교 예이고, `part2/samples/yaw_imu.jsonl`은 바이어스 실습에 제공하는 원본 기록입니다. 내 실행 결과와 구분해 읽습니다.

[1부 저장 단계](../매뉴얼.md#section-6) · [2부 결과 생성](../매뉴얼.md#section-15) · [바이어스 비교](../매뉴얼.md#section-17)


추가 실습: [거리·측정 방향 비교](../매뉴얼.md#section-18), [영점 보정·필터 응답 비교](../매뉴얼.md#section-19). 분석 입력은 `samples/sampling/`과 `part2/samples/yaw_imu.jsonl`입니다.

강의자료 16A–16D는 [센서 연결·발행 설정·터미널·RViz 확인](../매뉴얼.md#section-5) 순서로 따라갑니다.

장표 7·8은 높이별 실측 결과, 10은 거리·측정 방향 비교, 17은 1부 정리입니다. 상세 거리 비교는 매뉴얼 실습에서 이어갑니다.

IMU 자세 추정은 [실습](../매뉴얼.md#section-11)에서 시작합니다. `part2/samples/roll_imu.jsonl`은 기울기 기록이며, `part2/results/estimated_roll.json`과 `part2/results/attitude_comparison/`에서 추정 자세와 오차 추가 비교를 확인합니다.
