[기본 실습과 결과 경로](../매뉴얼.md#finish)에서 현재 실행 흐름을 확인합니다. 아래는 제공된 데이터·참고 그림의 위치입니다.

# 18강 결과 파일 찾기

모든 위치는 `lecture_18` 기준입니다. 기본 계산은 터미널에 출력하며 `--output`을 지정했을 때 JSON을 저장합니다. 비교 실험과 Episode 변환은 지정한 출력 경로에 결과를 만듭니다.

| 위치 예 | 만들어지는 단계 | 읽을 내용 |
|---|---|---|
| `results/attention_basic.json` | 실습 저장 명령 | score·weights·output |
| `results/attention05.json`, `attention2.json` | 실습 Attention | temperature·weights·entropy |
| `results/lr01.json`, `lr05.json`, `lr06.json` | 실습 학습률 | step별 w·prediction·loss |
| `results/bin4.json`, `bin16.json` | 실습 행동 분할 | 구간 번호·복원값·절댓값 오차 |
| `results/*_comparison.png` | visualize 명령 | 조건별 비교 그래프 |
| `results/episode_sample/episode.json` | 실습 Episode 변환 | 지시문·행동 정의·정렬된 표본 |
| `results/episode_sample/rgb/` | 실습 Episode 변환 | 정렬에 사용한 실제 RGB 이미지 |
| `results/episode_view.png` | 실습 확인 그래프 | RGB·관절 상태·명령·시각 차이 |

`docs/images/`는 매뉴얼과 비교할 예이고 `samples/pick_run/`은 변환 실습에 제공하는 원본 기록입니다. 내 실행 결과와 구분합니다. Episode를 옮길 때는 `episode.json`만 가져가지 말고 `rgb/`도 함께 복사합니다.

`calculate.py`와 `experiment.py`의 JSON, `visualize.py`의 PNG는 기존 파일을 덮어쓰지 않습니다. `build_episode.py`도 새 출력 폴더를 사용합니다. 같은 명령을 반복하면 새 회차가 생깁니다. 터미널에 표시된 이번 결과와 이전 회차를 비교합니다.

[매뉴얼](../매뉴얼.md) · [실습 종료와 결과 가져오기](../매뉴얼.md#finish)

실습은 `results/선택한이름/`에 `result.json`과 `comparison.png`, `--video` 선택 시 `comparison.mp4`를 저장합니다. [실행 방법](../매뉴얼.md#section-16)을 확인합니다.
