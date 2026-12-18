# 같은 프레임으로 비전 결과 읽기

`rgb.png`, `depth.npy`, `frame.json`은 Isaac Sim 손목 카메라에서 같은 촬영 시각에 저장한 데이터입니다. `grounding.json`은 이 RGB에 `a cup. a bottle. a red block.`을 입력한 Grounding DINO 결과입니다.

[실행 매뉴얼 3-5](../../매뉴얼.md#practice-5)에서 픽셀·Depth·CameraInfo·TF를 연결합니다. 단위와 좌표계는 `frame.json`을 확인합니다.

`scripts/pixel_lab.py`에서 표면을 직접 클릭하면 선택 원과 카메라·로봇 기준 좌표가 나타납니다. s 키로 선택한 점과 화면을 저장합니다.
