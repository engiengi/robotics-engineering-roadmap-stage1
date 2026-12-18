# 12강 문제 해결

오류가 나온 명령과 마지막 메시지를 먼저 확인합니다. 아래 명령은 별도 표시가 없으면 `lecture_12` 폴더에서 실행합니다. Brev는 브라우저 데스크톱 안의 터미널을 사용합니다.

## 시작·실행 방식 전환

| 증상 | 확인과 해결 |
|---|---|
| 11강 `local_setup.bash`가 없음 | `lecture_11`을 같은 상위 폴더에 두고 11강 MoveIt 빌드·첫 실행을 마칩니다. ZIP 압축 해제만으로 생기지 않습니다. |
| Docker 권한 오류 | 설치 후 로그아웃·로그인합니다. Brev에서는 서버 접속을 끝내고 다시 접속합니다. |
| 화면 인증·DISPLAY 오류 | 워크스테이션 Xorg 또는 Brev 브라우저 데스크톱 안에서 명령을 실행합니다. [Brev 안내](../student/brev_setup.md)를 확인합니다. |
| `simulation is already running` | 1부 sim과 2부 session을 동시에 켜지 않습니다. 수집·TF 창을 끝내고 `bash scripts/session.sh stop` 후 원하는 방식으로 시작합니다. |
| 조건 비교 중 A의 sim이 종료됨 | 3-1·3-2의 조건 실험 프로그램이 조건별로 시뮬레이터를 다시 시작합니다. B의 TF를 유지하고 실험 터미널이 끝날 때까지 기다립니다. |

## 카메라·좌표·보정

| 증상 | 확인과 해결 |
|---|---|
| `No synchronized RGB-D stream` | 작업셀이 준비되었는지, Play인지, B의 TF가 실행 중인지 봅니다. [2-3](../매뉴얼.md#resume)의 시작 순서를 따릅니다. |
| 출력 폴더가 이미 있음 | 같은 명령으로 다시 실행하면 새 회차를 만듭니다. 비교 창은 각 기본 이름의 최신 회차를 읽습니다. |
| 센서 크기·해상도 비교가 섞임 | 각 결과의 `scene_state.json`으로 focal·sensor width·해상도를 확인합니다. 한 번에 한 조건만 바꿉니다. |
| `plot_object_positions.py`에서 NumPy·Matplotlib 배열 오류 | 개인 Python 패키지가 시스템 패키지와 충돌했다면 `python3 -s scripts/plot_object_positions.py --output results/images/object_positions02`로 사용자 패키지를 제외하고 새 폴더에 실행합니다. 필요한 패키지는 `student/setup_host.sh`에서 설치합니다. |
| 3D 값이 물체 중심처럼 보이지 않음 | 선택 픽셀의 표면점입니다. 컵 내부·물체 경계·배경을 읽었는지 [3-5](../매뉴얼.md#practice-5)의 선택 원·픽셀과 비교합니다. |

## AI·움직임·집기

| 증상 | 확인과 해결 |
|---|---|
| AI worker 준비 실패 | `logs/session_ai.log`를 읽습니다. 첫 설치의 `containers.sh ai-setup`, `ai.sh --warmup-only`를 완료한 뒤 [2-3 통합 세션](../매뉴얼.md#resume-vision)에서 다시 시작합니다. |
| READY는 나왔지만 비전 창이 없음 | `start`는 준비 단계입니다. [3-3](../매뉴얼.md#practice-3)의 demo가 결과 창을 엽니다. |
| 검출 문구가 바뀌지 않음 | 입력창 Sent와 결과 창 프롬프트를 함께 봅니다. 문구 제어를 초기화하려면 demo·입력창을 닫고 session stop → start 순서로 재시작합니다. |
| detection 조회가 계속 기다림 | demo 실행 중에 조회해야 합니다. Ctrl+C로 끝내고 새 폴더의 demo가 결과를 내보낼 때 다시 조회합니다. |
| 손목 명령이 중복 Publisher 오류 | 다른 관절 명령·MoveIt을 종료합니다. 12강 기본 실습은 TF launch만 사용합니다. |
| 컵이 움직였는데 검출이 누락됨 | 저장 영상에서 가림·시야·Box와 ID 변화를 봅니다. 모델의 관찰 결과로 기록하고 성공한 프레임만 모아 해석하지 않습니다. |
| 선택 집기 결과가 12강 results에 없음 | `lecture_11/data/vision_pick/<실행 이름>`에 저장됩니다. |
| 선택 집기 실패 | [인식 기반 집기 안내](VISION_PICK.md)를 확인하고 11강 장면·MoveIt을 새로 시작합니다. 윗면이 보이는 시작 위치에서 새로 측정합니다. |

문제를 해결한 뒤 해당 실습의 화면과 결과 파일까지 확인합니다. [매뉴얼 목차로 돌아가기](../매뉴얼.md).
