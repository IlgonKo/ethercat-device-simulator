# Simulator scripts

## M3 FMU Runtime Emulator — RF-027

[독립 Docker 실행 및 검증 안내](../emulator/README.md)를 참조한다. `scripts/docker/emulator/`의 빌드·실행·종료 스크립트는 전용 Compose 프로젝트와 `emulator/.env`를 사용한다. 아래 v1.0 실행 절차와 분리되어 있다.

## Docker 운영 — Linux Edge PC

Compose 정의는 `docker/compose.yaml`, 외부 FMU override는 `docker/compose.external-fmu.yaml`에 있다. `scripts/docker/common.sh`가 새 파일 위치와 저장소 루트 `--project-directory`를 함께 지정한다. 실행 명령과 `.env`·state 경로는 동일하다.

Motion Server의 scripts/host/start.sh [--build], stop.sh 패턴을 참고했다. Simulator는 scripts/docker에 모은다. 어느 작업 디렉터리에서도 실행할 수 있으며 .env는 셸 코드로 실행하지 않고 prepare-env.py가 줄 연결을 처리해 build/compose.env로 정규화하고 Compose가 읽는다. 원본 .env는 변경하지 않는다. Python 3이 필요하다. 여러 줄 설정은 각 연결할 줄 끝에 역슬래시(\)가 필요하다. 정규화 파일은 생성물이며 직접 편집하지 않는다.

```bash
bash scripts/docker/start.sh --build  # 이미지 빌드 후 시작/재생성
bash scripts/docker/start.sh          # 기존 이미지로 시작/재생성, .env 반영
bash scripts/docker/status.sh
bash scripts/docker/logs.sh           # Ctrl+C는 로그 보기만 종료
bash scripts/docker/stop.sh           # 컨테이너 정리, 저장 데이터 유지
```

별도 빌드는 build.sh, NIC 없는 설정·모델·저장값 검증은 validate.sh다. validate.sh는 같은 저장소를 사용하는 서비스가 실행 중이면 거부한다. native 세션과 다른 Compose 프로젝트의 중복 사용은 서비스의 NIC/저장소 잠금 검사도 따른다.

start는 NIC를 실제로 연다. Motion Server를 정지하고 기존 native Simulator가 없는 상태에서 전환한다. 설정 변경 후 start는 컨테이너를 재생성하며 저장 데이터는 유지한다. healthcheck 성공은 프로세스 준비만 뜻하고 OP/PDO/WKC 정상 보장은 아니다. 자동 운전 재개를 수행하지 않는다.

## 유지한 개발·검증 도구

| 위치 | 이유 |
| --- | --- |
| linux/build-kickcat.sh | 직접 native 개발·디버깅용 C++ 의존성/toolchain 준비 |
| linux/build-cmmt.sh | 직접 native 개발·디버깅용 cmmt_simulator 빌드 |
| validation/validate-fleet.py | 물리 NIC 없는 C++/Python 계약 검사; 모델/바이너리 변경 검증 |
| validation/benchmark-role-index.py | 기존 모델 OD 조회 성능 회귀 검사 |
| validation/summarize-timing.py | Docker 로그의 C++ 계측 분석 |
| validation/summarize-python-timing.py | Docker 로그의 Python 계측 분석 |
| windows/sdo_checks.py | 테스트가 사용하는 SDO 복원 검사 라이브러리. Docker 실행 스크립트는 아님 |

Docker는 이제 Builder에서 C++ 의존성·KickCAT·Simulator·Linux Copley FMU를 소스로 빌드한다. 호스트 native 실행 파일은 사용하지 않는다. `start.sh --build`도 전체 소스 빌드이며 고정 이미지·입력을 먼저 준비한다. 자세한 준비 방법은 [배포 매뉴얼](deployment/README.md)을 따른다. Python 기능 모델은 저장소 내부 src/functional_model에서 포함한다.

## 삭제한 이전 진입점 (2026-10-26)

- linux/cmmt-session.py: stdin/SSH 수명 기반 native 실행, Docker 서비스로 대체.
- linux/diagnostic-session.py, run-simulator.sh, smoke-simulator.py, prepare-board-fixture.py: 초기 Board feasibility 전용 실행·fixture 경로.
- windows/diagnose-kickcat.py, diagnose-cmmt.py: 삭제한 native/Board 세션을 SSH로 실행하던 시험 진입점.
- windows/integration_bench.py, run-integration-bench.py, diagnose-integration.py, run-motion-server.py: native Simulator와 별도 Motion Server/Axis Panel 실행까지 소유하던 통합 벤치.

기존 RF/TD의 해당 명령은 당시 검증 이력이다. 현재 실행에는 위 Docker 스크립트를 사용한다. 삭제된 시험 진입점을 Docker 물리 회귀 시험으로 대체 완료했다는 뜻은 아니며 물리 PDO/WKC와 오류 복구 검증은 RF-012에 남는다. 필요하면 Git 이력에서 당시 코드를 확인할 수 있다.

## RF-016 개발 검증

```bash
python3 -m pip install -e .
python3 -m unittest discover -s tests
bash scripts/linux/build-cmmt.sh
python3 scripts/validation/validate-fleet.py --binary build/timing/cmmt_simulator
```

개발 검증에 --model-root는 사용하지 않는다. windows/export-model-source.py는 자체 모델 이관 후 삭제했다. tests/unit/test_sdo_restore.py는 Windows용 pysoem 의존성이 없는 환경에서는 건너뛴다.

## 오프라인 배포·재빌드

[배포 묶음 매뉴얼](deployment/README.md)을 따른다. `scripts/deployment/offline.py`는 export / verify / load-image / restore / rebuild를 제공한다. FMI 의존성은 wheel hash까지, C++ 의존성 소스와 FMU 소스는 SHA-256으로, Docker base/builder는 digest로 고정했다. 묶음은 운영 `.env`와 state를 포함하지 않으며 컨테이너를 자동 실행하지 않는다. 호스트 컴파일러는 필요 없으며 OS·Docker 및 기존 도구용 Python/Git은 별도 준비한다.

## 공압 실린더 FMU 오프라인 개발·검증

- `models/build-pneumatic-fmu.py`: 고정 공개 소스에서 Windows FMI 2.0 FMU 빌드.
  `--browser-only`는 Windows/Linux 모두에서 컴파일러 없이 Playground 단일 소스 2개를 생성한다.
- `validation/test-pneumatic-fmi2.py`: Windows FMI 2.0 왕복·파라미터·무공압 검증.
- `validation/test-pneumatic-fmi3.py`: Playground에서 내보낸 FMI 3.0 파일의 Linux 왕복·파라미터·
  무공압·Event Mode 검증. NIC와 운영 Docker를 사용하지 않는다.

선택한 IO 연결용 산출물은 FMI 3.0 Linux FMU이며, RF-013 4단계에서 모델 등록/IO 어댑터와 Docker 포함을 완료했다. 전체 혼합 물리 검증은 5단계다.
자세한 사용법은 [모델 README](../model_sources/pneumatic_cylinder/double_acting/README.md)를 따른다.

## IO FMU 빌드·패키징

- `models/build-analog-delay-fmu.py`: raw Int16 순수 지연 FMI 3.0 FMU를 Linux x86-64에서 빌드·검증한다. Docker builder에서 실행하므로 호스트 컴파일러가 필요 없다.
- `models/package-io-fmus.py`: dependency-inputs.json의 SHA-256과 대조해 사용자 제공 실린더 FMU를 원형 그대로 이미지에 포함한다.
- `docker/prepare-inputs.py`: 선택한 실린더 FMU를 model_artifacts 또는 docker/inputs에서 확보한다. 검증한 파일이 없으면 실패하며 웹 재Export를 자동 수행하지 않는다. 오프라인 배포 묶음도 이 입력을 포함한다.
- `tests/integration/test_io_fmu.py`: IO_TEST_FMU_DIR를 지정하면 실제 실린더/지연 FMU를 시험한다.
