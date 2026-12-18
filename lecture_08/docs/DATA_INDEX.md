# 8강 3부 결과 파일 찾기

아래 경로는 `lecture_08` 기준입니다. 제공된 예제는 실제 장치에서 기록한 데이터입니다. 모터를 연결하지 않아도 Python으로 값을 읽을 수 있습니다.

| 위치 | 열어서 볼 내용 |
|---|---|
| `samples/phact-phorce/current.csv` | 전류 목표·측정·오차·시간 |
| `samples/phact-phorce/position-pid.csv` | PID 위치 왕복의 목표·실제·전류 |
| `samples/phact-phorce/position-afc.csv` | 같은 목표에서 AFC를 추가한 기록 |
| `samples/phact-phorce/hand-original.csv` | 서보 OFF에서 손으로 움직인 각도 |
| `samples/phact-phorce/hand-edited.csv` | 범위와 시간을 바꾼 편집 목표 |
| `samples/phact-phorce/hand-replay.csv` | 편집 모션 재생의 PCM 목표·측정 위치 |
| `docs/images/phact-phorce/` | 장치 화면·장비 사진·실측 비교 그래프 |
| `docs/videos/phact-phorce/` | Studio 화면 녹화. 실물 모터 촬영과 구분 |
| `scripts/read_actuator_samples.py` | 모터에 연결하지 않는 기록 분석 도구 |

`position-*.csv`의 `reference`, `actual`, `error`는 rad이며 분석 도구는 degree로 바꿔 출력합니다. `currentActualA`는 모터 전류 신호입니다. 전원공급기의 DC 전류와 구분하세요. 선택 모드에서 제공되지 않은 부가 신호가 0으로 채워져 있을 수 있으므로, 모든 열을 실제 측정값으로 해석하지 않습니다.

`hand-original.csv`, `hand-edited.csv`의 `q1_deg`는 degree입니다. `hand-replay.csv`의 `pos_ref_1`, `pos_rad_1`은 rad이고, 같은 `sample_cycle`의 값을 비교합니다. 재생 구간의 시작 시각은 진단 로그로 추정했으므로 원본 손 동작과 정밀하게 동기화한 시각은 아닙니다.

[실습 §19](PHACT_PHORCE.md#section-19) · [보상 비교 §20](PHACT_PHORCE.md#section-20) · [손 동작 비교 §23](PHACT_PHORCE.md#section-23)
