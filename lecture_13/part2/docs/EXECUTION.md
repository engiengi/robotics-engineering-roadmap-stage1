# 13강 IMU 실습

[실습 3-3](../../매뉴얼.md#practice-3)에서 회전축·각도·시간을 바꾸고 실제 IMU 신호를 봅니다. 실행 폴더는 `lecture_13/part2`입니다.

LiDAR 세션을 먼저 종료하고 `scene/` 로봇 자산을 유지합니다. `scripts/session.sh start`로 켜고 실험 뒤 `scripts/plot_case.py`로 그래프를 엽니다. 종료는 `bash scripts/session.sh stop`입니다.

제공 기록의 영점·필터 비교는 [3-4](../../매뉴얼.md#practice-4)에서 진행합니다.

매 회전 후 그래프를 닫고 다음 조건을 실행합니다. `results/roll_run02`처럼 새 회차가 자동으로 생기며 그래프 명령은 최신 회차를 읽습니다. 매뉴얼에는 X10°/2초 → X20°/4초 → Y20°/4초 → Z90°/4초의 명령과 저장 순서, 각속도(rad/s)·적분각(°)·가속도(m/s²)의 읽는 법이 있습니다.
