# 상용 카메라 선정 연습

이번에는 제조사 사양을 작업 조건과 비교해 보겠습니다. [camera_selection.csv](camera_selection.csv)를 열면 수치·단위·출처·자료 확인일을 함께 볼 수 있습니다. 제품 이름보다 필요한 출력과 작업 거리부터 읽어 주세요.

가정할 작업은 거리 30–60 cm, 최소 물체 2 cm, 손목 장착, 이동 중 촬영입니다. RGB만 필요한지, 이번 실습처럼 픽셀의 Depth도 필요한지부터 정해 봅니다. 이 조건에 따라 후보가 달라집니다.

| 후보 | 적합한 요구 | 확정 전 확인할 조건 |
|---|---|---|
| Camera Module 3 Standard | 가벼운 고해상도 RGB 관측 | Rolling shutter의 이동 왜곡, CSI 연결 보드와 케이블, 실제 노출·처리 지연 |
| Raspberry Pi Global Shutter Camera | 이동 중 왜곡을 줄이는 RGB 관측 | 렌즈의 FOV·최소 초점거리, 렌즈·연결 보드 포함 무게, 외부 트리거 구성 |
| RealSense D405 | 가까운 물체의 정합된 RGB-D 관측 | 제조사 권장 7~50cm. 60cm 요구를 그대로 충족한다고 결론내릴 수 없음 |

이번 강의의 RGB-D 처리 흐름을 실물로 옮기는 후보로는 **관측 거리를 30~50cm로 제한한 D405**를 검토할 수 있습니다. 30~60cm 전체가 필수라면 이 비교만으로 최종 선정하지 않고 다른 Depth 후보를 추가해야 합니다. Raspberry Pi 두 후보는 단일 RGB 카메라이므로 단독으로 동일한 Depth 출력을 제공하지 않습니다. CSI 카메라는 일반 PC USB 카메라와 연결 방식도 다릅니다.

2cm 물체가 몇 픽셀인지는 해상도 숫자만으로 정해지지 않습니다. 작업 거리·수평 FOV로 작업 폭을 계산한 뒤 `물체폭/작업폭×영상폭`으로 예상 픽셀 수를 계산해 보세요. 실제 대상의 특징·가림·빛에서도 인식할 수 있는지는 별도로 확인합니다. 이는 핀홀 근사로 예상하는 값입니다.

시뮬레이션의 18mm 초점거리·24mm 수평 aperture·640×480은 교육용 가상 카메라 값입니다. 위 세 제품 중 하나를 정확히 복제한 센서 모델은 아닙니다. Depth도 렌더러가 제공한 이상적인 광학축 Z이며, 실물 Stereo의 반사·저텍스처·정합 오류를 모두 재현하지는 않습니다.

공식 출처:

- [Raspberry Pi 하드웨어 비교](https://www.raspberrypi.com/documentation/accessories/camera.html)
- [Global Shutter 제품 사양](https://www.raspberrypi.com/products/raspberry-pi-global-shutter-camera/), [외부 트리거·노출](https://www.raspberrypi.com/documentation/accessories/global-shutter-camera.html)
- [D405 제품 사양](https://www.realsenseai.com/products/stereo-depth-camera-d405/), [D400 데이터시트 2023-03](https://www.realsenseai.com/wp-content/uploads/2023/03/Intel-RealSense-D400-Series-Datasheet-March-2023.pdf)
- [OV9782 센서 사양](https://www.ovt.com/products/ov9782/), [공식 RealSense ROS2 드라이버](https://github.com/realsenseai/realsense-ros)

사양을 옮겨 적을 때는 단위와 측정 조건도 함께 적습니다. 예를 들어 D405 제품 페이지의 약 60 g과 2023 데이터시트의 58 g±10%는 문서·캡 포함 조건을 확인해 비교합니다. 센서 최대 FPS와 특정 해상도의 RGB·Depth FPS를 한 동작 모드의 성능처럼 합치지 않습니다.

**정리하기** — 후보마다 “충족한 조건 / 아직 확인할 조건 / 충족하지 못한 조건”을 한 줄씩 적고 [매뉴얼 3-1](../매뉴얼.md#practice-1)로 돌아갑니다. 공식 자료에서 찾지 못한 수치는 비워 두고, 실물 연결·노출·처리 지연을 확인할 항목으로 남겨 주세요.
