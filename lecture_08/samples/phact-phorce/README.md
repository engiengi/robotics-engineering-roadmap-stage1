# Phact·Phorce 측정 예제

Python 3.10 이상에서 `lecture_08` 폴더를 기준으로 실행합니다. 추가 패키지와 실제 모터는 필요하지 않습니다.

```bash
python3 scripts/read_actuator_samples.py current
python3 scripts/read_actuator_samples.py position
python3 scripts/read_actuator_samples.py hand
```

출력되는 `min`, `max`는 실제 값의 범위, `rms_error`는 오차의 RMS, `peak_error`는 최대 절대 오차입니다. 단위는 출력의 `unit`을 확인하세요.

위치 PID와 AFC는 각 한 번씩 기록했고 시작 위치가 다릅니다. 전체 기록 구간과 공통 2–10초 구간의 결과를 함께 읽습니다. 손 동작은 원본을 축소하고 느리게 편집한 뒤 재생한 기록입니다. 원본 그대로의 재현이나 공식 교시 보조 기능의 성능 측정으로 해석하지 않습니다.

CSV는 관찰과 분석용입니다. 파일을 그대로 다른 장치의 구동 명령으로 전송하지 않습니다. [열 설명과 그래프 위치](../../docs/DATA_INDEX.md)를 확인하세요.
