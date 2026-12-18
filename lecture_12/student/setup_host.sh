#!/usr/bin/env bash
# Install the course tools on an Ubuntu host with an NVIDIA driver.
set -euo pipefail
source /etc/os-release
[[ "$ID" == ubuntu ]] || { echo 'Ubuntu에서 실행해 주세요.'; exit 1; }
nvidia-smi >/dev/null || { echo '추가 드라이버에서 NVIDIA 드라이버를 설치하고 재부팅해 주세요.'; exit 1; }
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg git xauth x11-utils unzip rsync \
  python3 python3-tk python3-numpy python3-scipy python3-matplotlib python3-pil python3-opencv \
  ffmpeg fonts-noto-cjk wmctrl xdotool
if ! command -v docker >/dev/null; then
  sudo install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo tee /etc/apt/keyrings/docker.asc >/dev/null
  sudo chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" | sudo tee /etc/apt/sources.list.d/robot-course-docker.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
if ! command -v nvidia-ctk >/dev/null; then
  curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor --yes -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
  curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
    sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
    sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y nvidia-container-toolkit
fi
if ! sudo docker info --format '{{json .Runtimes}}' | grep -q '"nvidia"'; then
  sudo nvidia-ctk runtime configure --runtime=docker
  sudo systemctl restart docker
fi
sudo usermod -aG docker "$(id -un)"
echo '설치 완료. 로그아웃 후 다시 로그인하고 매뉴얼의 환경 확인을 실행하세요.'
