# ADR-005 — .env 장치 구성과 혼합 버스 번호 매핑

- 결정 상태: **채택** (현행 범위 기준; 본문의 보류·과거 제안은 구분)
- 최초 결정: 2026-09-15
- 현재 형식 결정: 2026-10-26 (.env 단일 설정으로 전환)
- 구현 상태: RF-011 축 구성·물리 검증 완료. CiA402 Drive와 Modular Remote I/O가 제품 범위이며 IO 설정 구현은 RF-013에서 진행.


## 2026-11-25 프로파일별 독립 구성

Soft ESC는 DT와 무관한 자체 장치 구성을 소유한다. CiA402 Drive와 EtherCAT Modular Device Profile 기반 Remote I/O를 같은 버스에 구성할 수 있도록 확장한다. 제품 범위와 달리 현재 로더는 축만 허용하므로 아래 AXIS 목록 규칙은 현재 축 계약이다.

IO는 장치·모듈/슬롯/채널과 선택 동작 모델의 입출력 연결을 구분한다. Loader/3축은 구성 사례이며 하드코딩하지 않는다. IO에서 AXIS 목록을 요구하지 않도록 검증을 프로파일별로 분리하고, 기존 축 설정 호환성을 유지한다. 모듈 선언 및 모델 인스턴스/binding 문법은 아래 채택 절을 따른다. 구현 전까지 운영 .env/.env.example에 미구현 키를 적용하지 않으며, 지원 모듈·실제 모델 변수 계약은 RF-013에서 관리한다.

BUS의 프로파일 선택과 동작 모델 선택은 분리한다. 축은 RF-014의 PRE-OP 동적 PDO/저장 계약을 유지한다. CPX는 .env의 모듈 구성과 ESI에서 고정 PDO를 생성하고 mapping/assignment 개별 읽기만 지원한다. SDO 매핑 변경·별도 CPX 매핑 저장/복원은 지원하지 않는다. 별도 .env PDO 설정을 추가하지 않으며 모듈 구성 변경은 정지·수정·재시작·Master 재검색으로 적용한다(RF-013).

## 현재 결정과 이전 결정 대체

사용자 결정으로 실행 설정과 장치 설정을 모두 Simulator 자체 .env에 통합한다. 2026-09-22 JSON 단일 형식 결정과 2026-10-26 초기 Docker의 .env + JSON 병행 구성을 대체한다. DEVICE_SIMULATOR_CONFIG_FILE 및 JSON 구성 로더는 제거하며 자동 fallback은 없다.

Motion Server는 독립 패키지다. 명명 규칙은 유사하게 사용하지만 Motion Server의 .env·설정 로더를 읽거나 자동 페어링하지 않는다. 장치 영구 파라미터 JSON과 KickCAT ESI/IPC용 내부 JSON은 구성 파일이 아니므로 유지한다.

## 설정 소유권

| 대상 | 기준 |
| --- | --- |
| Motion Server 전체 버스 | Motion Server 자체 .env |
| Simulator 실행·가상장치 | Simulator 자체 .env |
| 장치 영구 파라미터 | 별도 저장소; 안정적인 ID와 PARAMETER_SET 기준 |
| 실제/가상/논리 장치/DT 대응 | Orchestrator의 독립 Pairing 설정 |

## IO 모듈 선언 — 2026-11-25 채택·파서 구현

모듈 값의 문법은 Motion Server와 동일한 `슬롯: 모듈` 쉼표 목록으로 한다. 환경 변수 접두어만 패키지에 맞게 사용하며 Motion Server 설정 파일이나 파서에 런타임 의존하지 않는다.

```ini
DEVICE_SIMULATOR_IO_io0_MODULES=\
    1: DI:8, \
    2: DO:8, \
    3: AIO:4:4
```

CPX 내부 슬롯 0은 인터페이스, 모듈 슬롯은 1부터, 채널은 모듈별 0부터 시작한다. 기본 검증 구성은 DI8/DO8/AI4/AO4이며 모듈 정의는 각각 CPX-AP-I-8DI-M8-3P, CPX-AP-I-8DO-M8-3P, CPX-AP-I-4AI4AO-U-I-M12다. 제품 수량 제한이나 전체 모듈 지원을 의미하지 않는다. 자료형·프로세스 데이터 크기는 모듈 정의/ESI에서 가져온다.

Linux Motion Server의 실제 parser 및 ESI layout 검증으로 위 축약형을 확인했다. 혼합 아날로그 모듈의 전체 이름 표기는 현재 서버에서 추가 출력 비트를 채널 폭에 포함해 18-bit 추론 오류가 발생했다. 서버는 수정하지 않았으며 기본 예제는 검증된 축약형을 사용한다. 이 확인은 Soft ESC 구현·물리 통신 시험 완료를 뜻하지 않는다.

IO 모듈 구성과 동작 모델 생성/채널 binding은 별도 설정이다. 모델 인스턴스별 독립성과 연결 검증 원칙은 ADR-007을 따르며 모델 선언/binding 문법은 다음 절의 채택 내용을 적용한다.

## 모델 인스턴스·채널 binding 문법 — 2026-11-25 채택·구현

모듈 구성, 동작 모델 생성, 채널 연결을 별도 선언한다. IO 연결 모델의 인스턴스 목록은 `DEVICE_SIMULATOR_IO_MODELS`, IO별 연결 목록은 `DEVICE_SIMULATOR_IO_<io_id>_BINDINGS`를 사용한다.

```ini
DEVICE_SIMULATOR_IO_MODELS=\
    loader0: cylinder_100mm, \
    analog0: analog_test_preset

DEVICE_SIMULATOR_IO_io0_BINDINGS=\
    2:DO:0=loader0.extend, \
    2:DO:1=loader0.retract, \
    1:DI:0=loader0.retracted, \
    1:DI:1=loader0.extended, \
    3:AO:0=analog0.command, \
    3:AI:0=analog0.feedback
```

2026-11-26 결정으로 모델 선언의 오른쪽 값은 모델 종류 대신 프리셋 ID다. cylinder_100mm는 model_presets/pneumatic_cylinder/double_acting/cylinder_100mm.json의 ID이며 model=pneumatic_double_acting을 선택한다. analog_test_preset은 초기 논의의 자리표시자다. 구현에서는 analog_delay_16ms를 등록했으며 model_presets/signal_processing/delay/analog_delay_16ms.json으로 선택한다. command/feedback은 signed 16-bit raw 정수의 지연 입출력으로 확정했다. 프리셋 로더와 실린더/지연 모델 등록은 RF-013 4단계까지 구현했다.

모델 특성은 프리셋 JSON의 config, 인스턴스별 운전 조건·초기 조건은 `.env`의 `DEVICE_SIMULATOR_IO_MODEL_INSTANCES`에 둔다. 예: `cylinder0: supply_gauge_pressure:600000,opposing_force:0,initial_position:0,cylinder1: supply_gauge_pressure:600000,initial_position:0`. 그룹 사이에도 쉼표가 필요하다. 기존 CONFIG/CONDITIONS/INITIAL 분리 제안은 대체한다. 프리셋 특성의 `.env` 덮어쓰기는 제공하지 않으며 미지정 값은 FMU 기본값, 변경은 재시작 때 적용한다. 자세한 형식·검증은 [RF-013](../RF/RF-013-virtual-io.md)을 따른다.

| 항목 | 확정 문법/의미 |
| --- | --- |
| 모델 인스턴스 선언 | `인스턴스 ID: 프리셋 ID`의 쉼표 목록 |
| 채널 binding | `슬롯:DI/DO/AI/AO:채널 번호=인스턴스 ID.입출력명`의 쉼표 목록 |
| 방향 | DO/AO → 모델 입력, DI/AI ← 모델 출력. 별도 방향 기호를 추가하지 않음 |
| 장치 식별 | BINDINGS 환경 변수의 `<io_id>`로 대상 IO를 지정 |
| 연결 수 | DI/DO/AI/AO 모두 채널과 모델 신호가 1:1. 전체 binding의 채널 키와 인스턴스 신호 키 각각 중복 거부 |
| station 분산 | 같은 모델의 서로 다른 신호를 여러 io_id의 BINDINGS에서 연결 가능. 같은 station으로 제한하지 않음 |
| 미연결 채널 | 해당 채널 항목 생략. 기본값/보관 정책은 ADR-007 적용 |

실린더는 DO의 extend/retract와 DI의 extended/retracted만 지원한다. 실린더 AI/AO 연결은 지원하지 않으며 위 analog0는 별도 순수 지연 모델의 연결 예시다. RF-013 4단계에서 analog_delay_16ms 프리셋으로 제작/등록을 완료했다.

입출력명은 모델 어댑터가 연결하는 계약이다. FMU 내부 변수명·단위 변환은 모델별 매핑에서 처리하며 IO binding에 FMU 내부 구조를 직접 요구하지 않는다. 모델 종류와 인스턴스 ID를 구분하여 같은 모델 종류를 여러 독립 인스턴스로 생성할 수 있다.

문법 적용 범위는 우선 IO 연결이다. 기존 `DEVICE_SIMULATOR_AXIS_MODELS`는 유지하며 이 목록으로 통합하거나 기존 축 설정을 이관하지 않는다. 프리셋/IO_MODEL_INSTANCES는 위 결정으로 채택했으며 FMU artifact 선택·패키징의 세부 구현은 후속이다.

## 축 설정

```dotenv
KICKCAT_INTERFACE=enp1s0
DEVICE_SIMULATOR_STATE_DIR=./state
DEVICE_SIMULATOR_BUS=0:axis:cia402-drive,1:axis:cia402-drive
DEVICE_SIMULATOR_AXIS_NAMES=0:virtual-axis-0,1:virtual-axis-1
DEVICE_SIMULATOR_AXIS_MODELS=0:f_kr_cmmt,1:f_kr_cmmt
DEVICE_SIMULATOR_AXIS_MODES=0:linear,1:rotary
```

- BUS의 명시적 숫자는 로컬 Slave 번호다. 입력 나열 순서와 무관하게 정렬하고 중복·누락·음수·비정수를 거부한다.
- AXIS_NAMES/MODELS/MODES 목록은 필수다. 각 목록의 번호 집합은 BUS의 축 번호 집합과 정확히 같아야 하며 중복 번호와 누락을 거부한다. ID는 순서와 독립적인 영구 식별자다.
- 현재 축 타입은 cia402-drive이며 F-KR CMMT와 Copley 모델을 지원한다(RF-016/017). Demo는 f_kr_cmmt의 linear 3축 X1/Y/Z를 우선 사용한다. X2 Drive는 추가하지 않는다. IO의 .env 스키마는 RF-013에서 하드웨어 대조 후 확정한다.
- 축 ID 하나로 state/<ID>.json 파라미터와 PDO 매핑 저장소를 연결한다. 별도 PARAMETER_SETS 설정은 지원하지 않는다. 공간이 없으면 기본값으로 만들고 있으면 호환성을 검증한다. 기본 모델 preset은 linear_mm/rotary_deg다.
- PDO 매핑 선택·counts_per_unit·scale은 추가하지 않는다. 단위·스케일은 장치 파라미터 기준이고 동적 PDO는 RF-014다.
- 값은 한 줄의 리터럴로 작성한다. 따옴표와 주석은 지원한다. 제품 설정에 셸 명령·변수 치환을 사용하지 않는다. native 로더는 중복 키를 거부한다. Compose env_file의 문법 처리는 Compose가 담당한다.

## 과거 장기 목표의 번호와 ID 예시 — Demo 실제 버스 구성 아님

| 대상 | 전체 Slave 번호 | Simulator 내부 순서 | 서버 Axis 번호 | 서버 IO ID |
| --- | --- | --- | --- | --- |
| 실제 축 5대 | 0~4 | 해당 없음 | 0~4 | 해당 없음 |
| 실제 IO | 5 | 해당 없음 | 해당 없음 | io0 |
| 가상 축 5대 | 6~10 | 0~4 | 5~9 | 해당 없음 |
| 가상 IO | 11 | 5 | 해당 없음 | io1 |

이 예시는 각 축 Slave가 단축이고 IO를 제외한 축에 연속 Axis 번호를 부여하는 경우다. 실제 서버 설정·검색 결과에서 확인한다. Slave 번호와 Axis 번호를 같은 값으로 사용하지 않는다.

논리 축 0은 실제 Axis 0 / Slave 0과 가상 Axis 5 / Slave 6에 대응한다. 논리 IO는 서버 io0 / Slave 5와 서버 io1 / Slave 11에 대응한다. 가상 IO의 안정적인 장치 ID는 예시로 virtual-io0를 사용하며 구체적인 .env 필드는 RF-013에서 정한다. 서버 IO ID io1과의 연결은 라우터 설정에서 명시한다. 라우터 매핑은 이 관계를 명시적으로 기록한다.

버스 순서가 바뀌어도 안정적인 가상장치 ID와 그 파라미터는 유지한다. ID 중복·누락·지원하지 않는 타입·모델·IO 구성을 시작 전에 검사한다. Slave 순서만으로 다른 장치의 저장 설정을 자동 연결하지 않는다.

## 구성 변경과 물리 검증

장치 타입·수량·순서 변경은 정지 후 재구성하는 작업이다. 장치 구성을 그대로 두고 모드를 전환하는 것과 다르며 Master 쪽 설정 정합성 및 재검색 절차가 필요하다. 자동 파일 공유나 서버 설정 변경으로 해결하지 않는다.

설정 파일만으로 혼합 버스 물리 연결이 생성되지는 않는다. 실제 Slave 뒤에 Linux KickCAT을 연결했을 때 반환 경로, 다중 가상 Slave 검색·identity·PDO·OP 및 IO 모델이 동작하는지는 RF-011의 축 확장과 RF-013의 IO 확장에서 검증해야 한다. 12 Slave 예시는 합의한 목표이며 현재 통신 검증 결과가 아니다.

관련: [전체 구조](ADR-001-system-architecture.md), [영구 파라미터](ADR-004-parameter-sync-persistence.md), [구성 구현 RF-011](../RF/RF-011-device-configuration.md).


## Docker 설정 전달

Compose가 루트 .env를 env_file로 전달한다. 장치 JSON 파일 마운트와 DEVICE_SIMULATOR_CONFIG_FILE은 제거한다. 어댑터는 환경 변수에서 구성 객체를 만들고 모델에 전달한다. 임시 장치 구성 JSON도 생성하지 않는다. 호스트 DEVICE_SIMULATOR_STATE_DIR를 /state로 마운트하고 컨테이너에서는 같은 변수의 값을 /state로 고정해 /state에 저장한다. native 실행의 상대 STATE_DIR는 .env 파일 디렉터리를 기준으로 한다. [ADR-006](ADR-006-docker-deployment.md)을 참조한다.

명시적 번호 원칙은 유지한다. DEVICE_SIMULATOR_BUS의 숫자가 slave_index이며 0부터 연속이어야 한다. 순서를 바꿀 때 해당 세 가지 AXIS 목록의 번호도 함께 옮기되 ID는 유지한다.

## 시작·복원 규칙 (2026-09-22 확정)

- Docker는 .env 환경 변수를 사용한다. native 진단은 --env-file로 지정한다. 필수 축 설정 누락, 중복 ID/저장 공간, 미지원 장치·모델, 잘못된 번호 및 버스에 없는 AXIS 목록 항목을 거부한다. PDO/scale/preset 별도 설정은 지원하지 않는다.
- 전체 구성을 검증한 뒤 slave_index 순서로 축별 모델·OD·PDO를 생성한다. 실행 중 설정 재읽기·핫플러그는 지원하지 않는다. 변경은 정지·수정·재시작 후 Master 재검색으로 적용한다.
- id는 1~64자의 영문·숫자·밑줄·하이픈이며 첫 문자는 영문 또는 숫자다. 전체 장치 사이의 ID 중복을 거부한다. 저장 공간 이름은 경로로 해석하지 않는다.
- 없는 저장 공간은 기본값으로 생성한다. 기존 공간은 마지막 저장값을 복원한다. 저장된 장치 타입·모델 타입·linear/rotary가 다르면 시작을 거부하며 자동 변환·초기화하지 않는다. 새 장치로 시작하려면 새 ID를 지정하며 파라미터와 PDO 매핑 모두 새 저장소를 사용한다. 기존 장치를 유지하는 비호환 변경은 정지 후 별도로 처리한다.
- 저장 데이터 손상·누락된 파라미터·스키마/단위 불일치도 전체 시작 오류다. 기존 데이터는 덮어쓰지 않는다.
- 위치·속도·Controlword·Enable·Homing 완료 상태·진행 중 명령은 복원하지 않는다. 새 모델의 초기 정지 상태에서 시작한다. DT 위치 동기화는 RF-007의 별도 절차다.
- RF-011은 다중 구성·분리에 집중한다. 기존 모델의 제한 처리와 회전 경로 계산은 변경하지 않고 [RF-015](../RF/RF-015-axis-model-semantics.md)에서 논의한다.

## 초기 구현 이력 — 현행 저장/장애 정책은 RF-010/018 우선

- 구성 예시는 [.env.example](../../.env.example). 기존 단일 축 시험 도구의 명시적 무설정 경로는 유지하지만 잘못된 .env에서 이 경로로 fallback하지 않는다.
- RF-016에서 자체 모델을 src/functional_model/cia402_drive/behaviour_model/f_kr_cmmt로 이관했다. --model-root와 외부 Motion Server 스냅샷 런타임 의존은 제거했고, 기존 .env 및 영구 파라미터 identity는 유지한다.
- 파라미터 저장 대상은 현재 모델의 NON_PDO_CONFIGURATION_OD_ROLES 20개다. PDO 목표값·운전 상태·명령/상태 객체는 저장하지 않는다. 전체 OD 영구화와 동일하지 않다.
- 저장은 CMMT SDO 0x2005:03=1, 0x2005:01=1 요청으로 수행한다. 현행 메서드 계약은 [TD-007](../TD/TD-007-parameter-save-method-lifecycle.md)을 따른다: Ready(0) → Executing(1) → Ended(2)/Error(3), 명시적 Control=0 쓰기 후에만 Ready. 반복 Start는 재실행하지 않고 실행 중 초기화는 0x08000000 Abort로 거부한다. PRE-OP에서도 PDO 진행 없이 저장한다. 요청 시점 OD 사본을 파일 worker가 fsync·원자적 교체하고 실제 완료 뒤 결과를 게시한다. 파일 저장 실패는 메서드 Error와 저장 진단으로 처리하며 모델/Slave는 유지한다. SDO 쓰기 수락 응답 자체는 저장 완료를 의미하지 않는다.
- 저장 루트에 프로세스 단독 잠금을 걸고, 각 축 ID.json에 스키마·호환 메타데이터·값·체크섬을 기록한다. 백업/이관/관리 API 및 실제↔가상 동기화의 완료 검증은 RF-010/009에 남긴다.
- 실행 및 검증 절차: [RF-011](../RF/RF-011-device-configuration.md).

## 축별 설정 구조화 (2026-10-26)

Motion Server device/cmmt/.env.example의 MOTION_SERVER_CMMT_AXIS_PDO_CONFIGURATIONS처럼 번호:값 목록으로 구조화했다. 축마다 네 개 키를 반복하는 AXIS_0_ID 등의 형식은 제거했다. scripts/docker 진입점은 목록의 역슬래시 줄 연결을 정규화해 Compose에 전달한다. 원본 .env의 값과 순서는 유지한다. ID와 PARAMETER_SET의 값은 유지하며 자동 생성하지 않는다. 관리 NIC 변수와 해당 검사는 제거했다.

- 모델 표시 이름은 **F-KR Internal**, 설정 식별자는 공백 없는 `f_kr_cmmt`이다. 기존 저장 파라미터의 identity.model.type도 같은 식별자로 변경하며 값은 유지하고 checksum을 재계산한다. 실행 중 저장소는 수정하지 않는다.

- `config/`의 중복 예제는 제거했다. 개발용 `validate-fleet.py`도 기본적으로 루트 `.env`를 읽고 테스트 fixture는 `tests/fixtures`에서 관리한다.

## 프로파일과 모델 이름 분리 (2026-10-26)

BUS의 axis:cia402-drive는 기능 프로파일을 선택하고 AXIS_MODELS의 f_kr_cmmt는 자체 CMMT 동작 모델을 선택한다. 기존 cmmt-as/f_kr_internal 설정 별칭은 지원하지 않는다. EtherCAT identity·기본 PDO·Motion Server 설정은 기존 CMMT 호환 값으로 유지한다. state 파일의 identity.type과 identity.model.type도 새 이름으로 갱신하고 checksum을 재계산한다. 값·모드·parameter_set은 변경하지 않으며 정지 상태에서 백업 후 일회성 이관한다.

## 2026-11-26 RF-013 구현 상태

축/IO 혼합 BUS, IO 모듈·프리셋·IO_MODEL_INSTANCES·전역 1:1 binding 파서를 구현했다. 축 목록은 축 slave_index에만 대응한다. CPX 모듈 OD 간격은 ESI AP-Slot의 0x10, PDO 번호 간격은 1이며 별도 사용자 매핑 설정은 없다. Motion Server는 독립 설정의 MODULE_PDO_INDEX_STRIDE=0x10을 사용한다. 4단계에서 실제 IO FMU 어댑터를 연결했다. cylinder_100mm와 analog_delay_16ms 프리셋으로 모델을 생성하며 artifact 누락·계약 불일치는 시작 오류로 처리한다. [4단계 검증](../Validation/RF-013-stage4-20261126.md). [구현·검증](../Validation/RF-013-stage1-3-20261126.md).

## 축 ID로 영구 저장 키 통일 — 2026-11-26

- AXIS_PARAMETER_SETS 및 내부 장치 구성의 parameter_set 필드를 제거한다. 이전 키/필드를 무시하거나 자동 변환하지 않고 설정 오류로 반환한다.
- 기능 모델은 state/<axis ID>.json에서 파라미터를 저장·복원한다. parameters 하위 폴더를 만들지 않는다.
- Slave는 동일 ID로 기존 state/pdo-mappings/<ID의 UTF-8 hex>.json을 선택한다. 파일 형식·키 인코딩·저장 책임은 변경하지 않는다.
- 버스 번호 변경은 ID를 유지하면 두 저장소 모두 유지한다. ID 변경은 두 저장소 관점에서 새 장치다. 기존 ID 파일을 자동 복사/삭제하지 않는다.
- 기존 운영 파일은 이번 작업에서 정지·백업·충돌 검사·strict loader 검증 후 일회성 이름 이관한다. 저장 값·schema·checksum은 변경하지 않는다. 모델/모드/스키마 비호환 자동 이관은 제품 기능에 추가하지 않는다.
- [이관 및 검증](../Validation/Axis-ID-Storage-20261126.md).

2026-11-26 설정 이름을 AXIS_IDS에서 AXIS_NAMES로 변경했다. 고유 이름 값과 내부 id, 파라미터·PDO 저장 경로는 유지한다. 예전 AXIS_IDS 키는 명확한 설정 오류로 반환한다. `.env` 설정 바로 위에 저장소 연결 및 이름 변경의 의미를 주석으로 명시한다.
