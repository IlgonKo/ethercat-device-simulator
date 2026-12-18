# ADR-012 — 외부 동작 모델 실행과 프로파일별 공통 어댑터

- **결정 상태** 채택 · 2026-12-18
- **적용 범위** M3 목표 구조 · 설계 합의, 구현 미착수
- **현행 제품** v1.0 계열은 로컬 Functional Model Host에서 FMU를 실행한다. M3의 구현·검증 상태는 [프로젝트 계획](../project-plan.md)에서 관리한다.

## 결정 요약

Soft ESC는 외부 시뮬레이션 환경에서 실행되는 동작 모델을 동일 EtherCAT 버스의 가상 장치로 제공한다. Soft ESC가 장치 프로파일별로 공통 어댑터를 하나씩 구현한다. 동작 모델은 프로파일에 맞는 공통 입출력 계약을 제공하며, 제조사별 차이는 모델 쪽 Wrapper가 처리한다. M3의 실행 환경은 Omniverse다.

공통 입출력 계약은 이 프로젝트에서 정의한다. EtherCAT Master에는 기존 CiA 402 Drive 및 EtherCAT Modular Device Profile 인터페이스를 유지한다. 외부 모델의 변수명, FMU 파일 구조 또는 Omniverse 내부 식별자를 Master의 장치 인터페이스에 추가하지 않는다.

## 배경

기존 F-KR CMMT는 PP 명령 수락·궤적 생성·위치 계산을 한 FMU에서 처리한다. CopleyDriveSim은 위치를 count로 표현하고 Profile Velocity와 Profile Acceleration을 변경 가능한 FMI 파라미터로 받는다. 두 모델 모두 FMI를 사용하지만 입력의 의미와 지원 기능이 다르다. 다른 팀의 CMMT FMU가 제공하는 기능은 산출물과 동작 시험으로 확인해야 한다.

모델별 차이를 Soft ESC에서 계속 처리하면 FMU를 교체할 때마다 장치 측 코드를 수정해야 한다. 특히 속도 입력만 받는 모델의 PP 궤적을 Soft ESC의 실시간 시계로 생성하면 Time Gear 적용 시 궤적과 모델의 시간이 어긋난다. 그래서 동작 계산과 그에 필요한 보완 로직을 같은 시뮬레이션 시간에서 실행한다.

## 논리 구조와 실행 위치

가상 장치는 EtherCAT Slave와 기능 모델(Functional Model)로 구성된다. 기능 모델은 장치 프로파일, 어댑터, 동작 모델(Behaviour Model)을 묶는 논리적 단위이며 M3에서는 두 실행 환경에 걸쳐 동작한다.

```text
Orchestrator ── 운전 지령 ──▶ Motion Server
                                  │
                           공통 EtherCAT 버스
                            ├─ 실제 드라이브 / I/O
                            └─ Soft ESC
                                ├─ EtherCAT Slave · Mailbox · PDO / SDO
                                ├─ 장치 프로파일 · 장치별 OD
                                ├─ 프로파일별 공통 어댑터
                                └─ 모델 통신
                                      ↕ UDP Unicast · 고정 구조 바이너리
                                      Omniverse
                                      ├─ Simulation Runtime · ovFMI
                                      ├─ 동작 모델 · 필요 시 Wrapper + FMU
                                      └─ USD / PhysX
```

| 영역 | 책임 |
| --- | --- |
| Soft ESC의 EtherCAT Slave | AL 상태, Mailbox, SDO/PDO, 축 PDO 매핑 및 저장, CPX의 모듈 구성에 따른 고정 매핑 |
| Soft ESC의 장치 프로파일 | 장치 Identity·ESI, 장치당 단일 논리 OD, 접근 규칙, 파라미터 저장·복원, 채널 구성 |
| Soft ESC의 공통 어댑터 | OD·채널과 공통 모델 신호 사이의 타입·단위·의미 변환, 지원 조건 확인, 반환값을 같은 장치에 반영 |
| Soft ESC의 모델 통신 | 모델 인스턴스별 입력 전달·결과 수신, 연결 상태와 피드백 유효성 확인, 통신 장애 처리 |
| Omniverse의 실행 환경 | FMU 생성·초기화·Step·Reset·종료, 시뮬레이션 시계 및 FMU와 PhysX의 진행 순서 관리 |
| 동작 모델과 Wrapper | 드라이브 운전 상태 머신, 명령 수락, 궤적 생성, 위치·속도, 도달·Fault 등 지원 동작을 계산하고 일관된 결과 제공 |
| Orchestrator | DT Only / Sync 결정, Pairing과 명령 분배, 공정 및 복구 정책 |

### 프로파일별 공통 어댑터

- **CiA 402 Drive**는 어댑터 구현 하나를 재사용한다. 축마다 OD, 명령·피드백, 모델 인스턴스 연결과 상태를 독립적으로 유지한다. 동일 계약을 만족하는 새 모델은 설정과 연결 대상을 바꿔 사용할 수 있어야 한다.
- **Modular Remote I/O**는 별도 공통 I/O 어댑터를 둔다. 기존 station·모듈·채널과 모델 신호 간 바인딩을 유지한다. 한 station에 여러 모델이 연결되거나 한 모델이 여러 station의 채널을 사용할 수 있다. 개별 신호의 1:1 연결 원칙은 유지한다. 실린더는 DO/DI를 사용한다. 축의 상태 머신을 I/O에 요구하지 않는다.
- 프로파일과 제품별 장치 설명은 계속 구분한다. 동일한 모델 계약을 준수해도 새로운 제품의 Identity·ESI·제조사 OD까지 자동 지원되는 것은 아니다.

### 모델별 차이와 Wrapper

| 제공받은 모델 | 동작 모델 측 처리 |
| --- | --- |
| 공통 계약을 이미 충족하는 FMU | 직접 연결한다. F-KR CMMT는 [ADR-013](ADR-013-drive-model-interface.md)에 따른 입력명 3개 변경과 재빌드 후 일치 여부를 검증한다. |
| 변수명·단위·파라미터 적용 방식이 다른 FMU | Wrapper에서 변환한다. 예를 들어 Copley의 count 변환과 tunable parameter 적용을 이곳에서 처리한다. |
| 속도 입력으로 위치만 계산하는 FMU | 필요한 드라이브 상태 전이·PP 명령 처리·가감속 궤적·도달 판정을 Wrapper에서 보완해 외부에 하나의 드라이브 FMU 계약을 제공한다. |

동일 기능을 FMU와 Wrapper에서 중복 계산하지 않는다. Wrapper로 보완할 수 없는 기능은 지원 범위에서 명시한다. 미지원 기능을 성공으로 보고하거나 토크 등 계산하지 않은 물리량을 유효한 값으로 꾸미지 않는다. 외부 FMU를 실제로 묶는 방법은 배포 권한·재패키징 조건·실행 호환성을 확인한 뒤 정한다.

## 전체 가상장치의 비동기 일괄 교환

`ACTIVE`에서 Soft ESC는 **이번 EtherCAT 주기의 명령을 Omniverse로 보내고, 이번 응답에는 이미 확보한 최신 유효 상태를 사용한다.** 주기 N의 명령을 처리한 결과는 빨라도 N+1부터 Motion Server에 반환한다. N+1 응답을 구성할 때까지 새 결과가 도착하지 않으면 직전 상태를 유지한다. 고정된 한 주기 안에 계산이 끝난다는 보장은 없다.

### 주기 데이터 전송

Soft ESC와 Omniverse는 각각 통신 모듈을 두고 **UDP Unicast로 세션 내 배치가 고정된 바이너리 데이터**를 교환한다. 양쪽은 송신과 수신을 독립적으로 처리한다. 누락된 주기 데이터는 재전송하지 않고 다음 송신 시 최신값을 보낸다.

- Session ID로 현재 세션과 이전 세션을 구분한다. Sequence Number로 같은 세션의 중복과 순서 역전을 판별한다. 이전 세션, 중복 또는 오래된 패킷으로 버퍼를 덮어쓰거나 Watchdog을 갱신하지 않는다.
- 두 식별자는 통신 모듈에서 처리한다. 동작 모델의 입력·출력 변수나 드라이브 명령 수락 신호에 추가하지 않는다.

### 양방향 Watchdog

다섯 메시지 모두 26바이트 공통 헤더의 마지막 2바이트에 `watchdog_counter`(WD)를 둔다. 양쪽은 주기 이미지의 WD로 통신 진행 여부를 감시한다. 별도 Heartbeat나 명령별 ACK 패킷을 추가하지 않는다. 방향별 `sequence_number`는 중복·역순 판정에 사용한다. WD가 진행해도 FMU의 계산 완료나 명령 수락까지 확인할 수는 없다.

| 상황 | WD 규칙 |
| --- | --- |
| 새 세션 수립·재연결 | 이전 세션의 WD와 수신 이력을 폐기하고 0에서 시작한다. `SESSION_REQ`, `SESSION_ESTABLISHED`, `SESSION_REJECTED`는 항상 0이다. 같은 요청의 재시도나 응답 중복으로 진행 중인 세션의 WD를 초기화하지 않는다. |
| 첫 유효 입력 수신 전 | Omniverse가 먼저 보내는 `MODEL_OUTPUTS`의 WD는 0이다. 이 출력은 최초 피드백으로 사용할 수 있지만 왕복을 확인한 것은 아니다. |
| Soft ESC → Omniverse | `ACTIVE`의 첫 `MODEL_INPUTS`는 WD 1이다. 이후 응답을 기다리지 않고 매 EtherCAT 주기에 WD를 진행시킨다. 입력 데이터가 같아도 새 주기이면 WD가 진행한다. |
| Omniverse → Soft ESC | 마지막으로 수락한 유효 입력의 WD에 1을 더해 `MODEL_OUTPUTS`에 넣는다. 새 유효 입력이 없으면 출력 순번이 증가해도 WD는 그대로 유지한다. |
| 순환 | UInt16 덧셈은 `(WD + 1) mod 65536`을 적용한다. 65535 다음은 0이다. 정상 주기 교환에서 0도 유효하며 세션 초기화로 간주하지 않는다. |

예를 들어 입력 WD가 1, 2, 3이면 출력 WD는 4가 될 수 있고, 이후 입력이 5, 6이면 출력은 7이 될 수 있다. 양쪽의 송신 주기가 다르므로 모든 값이 차례로 도착하거나 홀수·짝수가 교대할 필요는 없다. 입력 WD가 65535인 경우 출력 WD는 0이다. 같은 입력에 대해 출력을 여러 번 전송해도 0을 유지한다.

- 현재 세션의 완전하고 유효한 새 이미지만 평가한다. Omniverse는 입력 WD를, Soft ESC는 반환 WD를 감시한다. 순서는 방향별 순번으로 검증한다. WD의 숫자 크기만으로 순환 전후를 판단하지 않는다.
- 같은 WD를 담은 새 이미지로 데이터는 갱신할 수 있으나 감시 시간은 연장하지 않는다. 세션 메시지와 중복·역순·불완전한 이미지도 감시 시간을 연장하지 않는다.
- 정상 교환 중 양측 모두 Time Gear와 독립적인 로컬 실제 경과 시간으로 **500 ms** 동안 상대 WD가 진행하지 않으면 세션을 무효화하고 주기 송신을 중단한다. 출력 방향만 끊기면 Soft ESC의 송신 중단 후 Omniverse가 만료될 수 있다. 양쪽의 검출 시각이 같을 필요는 없다.
- 최초 데이터 대기는 양쪽 모두 5,000 ms다. Soft ESC는 첫 입력 송신 시점부터 반환 WD를, Omniverse는 첫 유효 입력 수신 시점부터 입력 WD를 각각 500 ms 기준으로 감시한다. 최초 연결과 재연결에 같은 규칙을 적용한다.

### 전체 가상장치 Process Image 일괄 전송

**모든 가상 Drive와 Remote I/O의 주기 데이터를 방향별로 하나의 Process Image에 담아 일괄 전송한다.** 같은 시점의 축과 I/O 상태를 함께 적용하고, 장치마다 헤더와 송수신 처리를 반복하는 비용을 줄인다. 이 범위는 Soft ESC가 제공하는 가상장치에 한정한다.

| 방향 | 한 이미지에 담는 데이터 | 적용 기준 |
| --- | --- | --- |
| Soft ESC → Omniverse | 같은 EtherCAT 주기에서 구성한 전체 동작 모델 인스턴스의 표준 입력 | Omniverse가 완성된 입력 이미지를 같은 Simulation Step 경계에서 함께 적용한다. |
| Omniverse → Soft ESC | 같은 Simulation Step 기준의 전체 동작 모델 인스턴스의 표준 출력 | Soft ESC가 완성된 최신 출력 이미지를 한 번에 교체하고 이후 EtherCAT 응답에 사용한다. |

### 동작 모델 인스턴스 기준의 데이터 구성

**Process Image의 데이터 단위는 동작 모델 인스턴스다.** Omniverse는 각 인스턴스와 표준 입출력 신호만 알면 된다. EtherCAT Slave 순서, OD 주소, PDO 배치, CPX station·모듈·채널 번호와 바인딩은 Soft ESC가 관리하며 Omniverse에 전달하지 않는다.

- **Drive** — Soft ESC의 공통 어댑터가 각 축 OD와 [ADR-013](ADR-013-drive-model-interface.md)의 표준 입력 17개·출력 4개를 양방향으로 변환한다.
- **Remote I/O** — Soft ESC의 공통 I/O 어댑터가 기존 채널 바인딩에 따라 DO·AO에서 동작 모델 입력을 구성하고, 반환된 모델 출력을 DI·AI에 반영한다. 한 station에 연결된 여러 모델은 인스턴스별로 구분한다. 여러 station에 걸친 한 모델은 이미지에 한 번만 포함한다.

예를 들어 [두 station 시험 구성](../../tests/fixtures/cpx-fmu.env)에서 `cylinder0.extend`와 `cylinder0.retract`는 각각 `io0`와 `io1`에서 온다. Omniverse는 `cylinder0`의 두 입력을 함께 받고 `extended`와 `retracted`를 반환한다. 같은 모델 신호를 다른 CPX 채널로 옮겨도 Omniverse의 입출력 계약은 유지된다.

### Remote I/O 공통 입출력 계약

방향은 동작 모델 기준이며 오프셋은 인스턴스 블록의 `data` 시작 기준이다. 두 인터페이스 모두 입력 2바이트, 출력 2바이트다. CPX 채널 순서와 아래 신호 순서는 독립적이다.

| Interface Type | 방향 | 오프셋 | 표준 신호 | 형식 | CPX | 기존 FMU 변수 |
| --- | --- | ---: | --- | --- | --- | --- |
| 복동 실린더 `0x0101` | 입력 | 0 | `extend` | Boolean | DO | `extend_command` |
| 복동 실린더 `0x0101` | 입력 | 1 | `retract` | Boolean | DO | `retract_command` |
| 복동 실린더 `0x0101` | 출력 | 0 | `extended` | Boolean | DI | `extended_sensor` |
| 복동 실린더 `0x0101` | 출력 | 1 | `retracted` | Boolean | DI | `retracted_sensor` |
| 아날로그 지연 `0x0201` | 입력 | 0 | `command` | Int16 | AO | `command` |
| 아날로그 지연 `0x0201` | 출력 | 0 | `feedback` | Int16 | AI | `feedback` |

- Boolean은 신호당 1바이트로 0 또는 1을 쓴다. 유효한 전진·후진 지령은 동시 ON과 동시 OFF를 포함해 그대로 전달한다. 인터록과 공정 Timeout은 상위 애플리케이션에서 판단한다.
- 아날로그 값은 Little Endian 부호 있는 16비트 정수(-32768~32767)를 그대로 전달한다. 물리량 변환이나 자동 범위 보정은 하지 않는다.
- Omniverse가 실린더의 형상·운전 조건·초기 위치와 아날로그 지연 시간·이력을 관리한다. 위치·속도·압력·힘 등 기구 모델에 필요한 결과는 Omniverse 내부에서 사용한다. [실린더 모델](../../model_sources/pneumatic_cylinder/double_acting/SoftESCDoubleActingCylinder.mo)과 [지연 모델](../../model_sources/signal_processing/delay/modelDescription.xml)의 CPX 연결 신호만 주기 이미지에 포함한다.

#### EtherCAT station의 OP 이탈

**OP를 벗어난 station의 출력은 DO OFF, AO raw 0으로 전환하고 동작 모델 계산은 계속한다.** Soft ESC가 해당 station에 연결된 모델 입력에만 적용한다. `input_valid` 필드를 추가하지 않는다. 여러 station에 걸친 인스턴스에서는 정상 station의 유효한 지령을 유지한다.

- OP 복귀 후 새 유효 RxPDO를 받기 전까지 OFF/0을 유지한다. 이전 지령을 재생하지 않는다. DI·AI는 유효한 모델 피드백을 사용한다. 실린더 양쪽 DO가 OFF여도 강제 정지·후진이나 센서 초기화를 합성하지 않는다.
- 이 결정은 M3에서 [RF-013](../RF/RF-013-virtual-io.md)의 입력 station OP 이탈 시 계산 일시정지 동작을 대체한다. 필수 채널의 구성 누락과 OP 이탈을 구분한다.
- Festo CPX-AP-I-EC-M12 사용 설명서 2025-05d 30쪽 표 39는 SAFE-OP에서 출력 유지를 설명한다. CPX-AP-I-8DO-M8-3P와 CPX-AP-I-4AI4AO-U-I-M12의 ESI는 별도의 장애 시 동작(`Behavior in fail state`) 기본값으로 `Reset outputs`를 정의한다. 모든 OP 이탈에 OFF/0을 적용하는 것은 Soft ESC의 선택이다. AO raw 0에 대응하는 물리 출력은 채널 설정에 따라 달라진다.

### 사전 정의한 인스턴스 이름으로 연결

Soft ESC와 Omniverse는 동일한 동작 모델 인스턴스 이름을 사전에 설정한다. Soft ESC는 **매 송신 주기마다 각 인스턴스 이름과 해당 모델의 표준 입력 데이터를 한 쌍으로** Process Image에 담는다. Omniverse는 수신한 이름으로 입력을 적용할 인스턴스를 찾는다. 초기 접속 시 숫자 Model ID를 협상하거나 패킷 순서와 EtherCAT Slave Index로 대상을 결정하지 않는다.

| 대상 | [Soft ESC 설정](../../.env.example) | 송신 항목 예시 |
| --- | --- | --- |
| Drive | `DEVICE_SIMULATOR_AXIS_NAMES`의 축 이름 | `virtual-axis-0` + Drive 표준 입력 17개 |
| Remote I/O에 연결된 모델 | `DEVICE_SIMULATOR_IO_MODELS`의 `인스턴스:프리셋` 중 인스턴스 이름 | `cylinder0` + `extend`, `retract` |

한 Process Image에 참여하는 모든 축과 I/O 동작 모델의 인스턴스 이름은 서로 달라야 한다. 같은 `f_kr_cmmt` 모델이나 `cylinder_100mm` 프리셋을 여러 인스턴스가 공유해도 각각의 이름으로 구분한다. 이름은 통신 계층에서 사용하며 FMU의 표준 입력 변수 수에는 포함하지 않는다.

### 바이너리 데이터 표현

Soft ESC와 Omniverse는 양방향 모두 동일한 규칙으로 26바이트 공통 헤더, 인스턴스 블록과 모델 신호를 직렬화한다. 적용 범위는 UDP 페이로드다. IP·UDP 헤더와 EtherCAT 측 데이터 형식은 그대로 유지한다.

| 항목 | 표현 |
| --- | --- |
| 다중 바이트 수치 | Little Endian. 최하위 바이트부터 기록 |
| 부호 있는 정수 | 지정된 비트 폭의 2의 보수 |
| Float64 | IEEE 754 binary64, 8바이트 |
| Boolean | UInt8 한 바이트. False는 0, True는 1 |
| 문자열 | ASCII. 인스턴스 이름은 길이 필드가 지정한 바이트만 기록 |
| 정렬 | 필드 및 블록 사이에 패딩 없음 |

예를 들어 UInt16 `0x1234`는 `34 12`, Int8 `-3`은 `FD`, Float64 `1.0`은 `00 00 00 00 00 00 F0 3F`로 전송한다. ASCII 문자열은 문자 순서를 유지한다.

### 공통 헤더 (26바이트)

모든 메시지에 동일한 헤더를 사용한다. 오프셋은 메시지 시작을 0으로 하는 바이트 위치다. 필드 사이에 패딩을 두지 않으며 주기 데이터의 첫 인스턴스 블록은 오프셋 26에서 시작한다.

| 오프셋 | 필드 | 자료형 | 바이트 수 | 의미 |
| ---: | --- | --- | ---: | --- |
| 0 | `protocol_version` | UInt16 | 2 | 통신 규격 버전. 초기값 `0x0001` |
| 2 | `message_type` | UInt16 | 2 | 아래 메시지 타입 표의 코드 |
| 4 | `session_id` | UInt64 | 8 | Soft ESC가 세션 시작 시 임의로 생성하고 Omniverse가 해당 세션의 응답과 출력에 그대로 포함하는 값 |
| 12 | `sequence_number` | UInt64 | 8 | 해당 세션에서 송신 측이 방향별로 독립 관리하는 순번 |
| 20 | `instance_count` | UInt16 | 2 | 주기 이미지의 블록 수 또는 세션 요청의 설명 수. 성공 응답은 0 |
| 22 | `payload_length` | UInt16 | 2 | 26바이트 공통 헤더를 제외한 페이로드의 바이트 수 |
| 24 | `watchdog_counter` | UInt16 | 2 | 양방향 통신 감시 카운터. 세션 메시지는 0, 주기 이미지는 위 WD 규칙 적용 |

- **세션** — 새 세션에서는 새 Session ID를 사용한다. 수신 측은 현재 세션에 속한 데이터만 적용한다. 임의로 생성한 ID의 숫자 크기로 세션의 선후 관계를 판정할 수 없다.
- **순번** — 입력과 출력의 송신 주기가 다르므로 각 수신 측은 같은 세션, 같은 방향에서 마지막으로 수락한 순번과 비교한다. 더 최신인 유효 이미지를 적용하고 중간 누락분은 기다리지 않는다. 출력 순번은 특정 입력 명령의 수락이나 처리 완료를 의미하지 않는다.
- **길이와 개수** — 수신 측은 완성된 이미지가 `26 + payload_length`바이트이고, 블록 수가 `instance_count`와 일치하며, 각 블록 길이의 합이 `payload_length`와 일치하는지 확인한다. 이름과 블록의 메타데이터도 길이에 포함한다.
- **시간 감시** — Timestamp를 추가하지 않는다. 500 ms 감시를 시작한 뒤 상대 WD가 처음 진행할 때까지는 감시 시작 시각을, 이후에는 마지막 진행을 확인한 로컬 시각을 기준으로 실제 경과 시간을 잰다. 중복·역순·불완전한 이미지와 이전 세션은 제외한다.

### 메시지 타입

공통 헤더의 `message_type`은 패킷의 용도를 나타낸다. 아래 다섯 메시지는 같은 UDP 통신 경로와 26바이트 공통 헤더를 사용한다.

| 코드 | 메시지 타입 | 방향 | 의미 |
| --- | --- | --- | --- |
| `0x0001` | `MODEL_INPUTS` | Soft ESC → Omniverse | 전체 동작 모델의 입력 이미지 |
| `0x0002` | `MODEL_OUTPUTS` | Omniverse → Soft ESC | 전체 동작 모델의 출력 이미지 |
| `0x0010` | `SESSION_REQ` | Soft ESC → Omniverse | 지정한 Session ID로 통신 세션 수립 요청 |
| `0x0011` | `SESSION_ESTABLISHED` | Omniverse → Soft ESC | 요청 수락, 구성 검증 및 모델 데이터 교환 준비 완료 |
| `0x0012` | `SESSION_REJECTED` | Omniverse → Soft ESC | 세션 수립 거부 |

### 세션 메시지 페이로드와 모델 일치 범위

**Soft ESC가 요청한 인스턴스 전체를 검증한다(방안 B).** Omniverse는 각 요청 이름에 대응하는 인스턴스를 찾아 인터페이스 종류와 방향별 데이터 길이를 대조한다. 요청 목록 내 이름은 고유해야 한다. 요청한 대상 중 하나라도 없거나 계약이 다르면 세션 전체를 거부한다. 구성은 일치하고 필수 모델이 아직 준비 중이면 준비를 기다린다.

Omniverse에만 있는 모델은 연결 조건이나 해당 세션의 주기 이미지에 포함하지 않는다. 예를 들어 Soft ESC가 가상축 3개와 실린더 2개를 요청했다면 Omniverse에 별도 컨베이어와 센서가 있어도 이 5개만 일치하면 된다. 요청한 실린더 하나가 없으면 `INSTANCE_NOT_FOUND`로 거부한다.

#### SESSION_REQ (0x0010)

26바이트 공통 헤더 뒤에 아래 인스턴스 설명을 `instance_count`개 연속 배치한다. 요청에는 모델의 실제 운전 지령을 싣지 않는다. 이름은 주기 데이터와 같은 ASCII 규칙을 따르며 수치는 Little Endian으로 기록한다.

| 순서 | 필드 | 자료형 | 바이트 수 | 의미 |
| --- | --- | --- | ---: | --- |
| 1 | `name_length` | UInt8 | 1 | 이름 길이 N (1~64) |
| 2 | `instance_name` | ASCII | N | 사전 정의한 인스턴스 이름 |
| 3 | `interface_type` | UInt16 | 2 | 표준 입출력 계약 코드 |
| 4 | `input_length` | UInt16 | 2 | Soft ESC → Omniverse 모델 입력 데이터 길이 |
| 5 | `output_length` | UInt16 | 2 | Omniverse → Soft ESC 모델 출력 데이터 길이 |

두 길이는 각 방향의 주기 블록에서 `data`만 센다. 인스턴스 설명 하나는 `7 + N`바이트이며 `payload_length`는 모든 설명 길이의 합이다. 이름·종류·길이 정보만 전달하므로 입력과 출력 데이터 자체의 길이를 요청 크기에 더하지 않는다.

| DT Demo 예시 | 개수 | 코드 | 입력 / 출력 (바이트) | 설명 합계 (바이트) |
| --- | ---: | --- | --- | ---: |
| `virtual-axis-0`, `virtual-axis-1`, `virtual-axis-2` | 3 | `0x0001` | 117 / 19 | 3 × (7 + 14) = 63 |
| `loader1`, `loader2` | 2 | `0x0101` | 2 / 2 | 2 × (7 + 7) = 28 |

이 예시의 `instance_count`는 5, `payload_length`는 91이다. 공통 헤더를 포함한 요청은 117바이트다.

#### SESSION_ESTABLISHED (0x0011)

요청의 Session ID를 그대로 반환한다. `instance_count = 0`, `payload_length = 0`이며 공통 헤더 26바이트만 보낸다. Soft ESC는 `READY`에서 첫 유효 `MODEL_OUTPUTS`를 기다린다.

#### SESSION_REJECTED (0x0012)

요청의 Session ID와 함께 거부 사유 및 관련 인스턴스 이름을 반환한다.

| 순서 | 필드 | 자료형 | 바이트 수 | 의미 |
| --- | --- | --- | ---: | --- |
| 1 | `reason_code` | UInt16 | 2 | 거부 사유 |
| 2 | `name_length` | UInt8 | 1 | 이름 길이 N |
| 3 | `instance_name` | ASCII | N | 오류와 관련된 인스턴스 이름 |

`payload_length`는 `3 + N`이며 전체 메시지는 `29 + N`바이트다.

| 코드 | 이름 | 거부 사유 |
| --- | --- | --- |
| `0x0001` | `VERSION_MISMATCH` | 프로토콜 버전 불일치 |
| `0x0002` | `INSTANCE_NOT_FOUND` | 요청한 인스턴스 없음 |
| `0x0003` | `INTERFACE_MISMATCH` | 인터페이스 종류 불일치 |
| `0x0004` | `INPUT_LENGTH_MISMATCH` | 모델 입력 길이 불일치 |
| `0x0005` | `OUTPUT_LENGTH_MISMATCH` | 모델 출력 길이 불일치 |
| `0x0006` | `DUPLICATE_INSTANCE` | 요청 목록의 인스턴스 이름 중복 |
| `0x0007` | `SESSION_BUSY` | 기존 활성 세션으로 인해 새 세션을 수락할 수 없음 |

동일한 세션 수립 요청의 재시도는 별도 세션의 경합과 구분한다. 거부 응답의 `instance_count` 값과 특정 인스턴스에 속하지 않는 오류의 이름 표기 규칙은 미정이다.

### 인스턴스 블록의 바이너리 형식

양방향 모두 공통 헤더 뒤에 인스턴스별 블록을 연속 배치한다. 매 주기 이름과 데이터를 함께 보낸다. Soft ESC에서 Omniverse로 보낼 때는 표준 입력을, 반대 방향으로 보낼 때는 표준 출력을 `data`에 담는다. 필드 사이에 정렬용 패딩을 넣지 않는다.

| 순서 | 필드 | 자료형 | 바이트 수 | 의미 |
| ---: | --- | --- | ---: | --- |
| 1 | `name_length` | UInt8 | 1 | 뒤따르는 이름의 실제 바이트 수 N (1~64) |
| 2 | `instance_name` | ASCII | N | 사전에 정의한 인스턴스 이름. Null 종료 문자와 빈 공간 채움 없음 |
| 3 | `interface_type` | UInt16 | 2 | 표준 입출력 인터페이스 종류. 수신 측의 모델 계약과 대조 |
| 4 | `data_length` | UInt16 | 2 | 뒤따르는 `data`만의 바이트 수 D |
| 5 | `data` | Binary | D | 해당 인스턴스의 방향별 표준 신호 |

이름은 [기존 설정 규칙](../../src/functional_model/configuration.py)의 `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`을 따른다. `interface_type`은 같은 인터페이스를 사용하는 여러 인스턴스가 공유한다. 인스턴스의 연결 키는 이름이다.

블록 시작 위치가 B이면 데이터 시작 위치는 `B + 5 + N`, 다음 블록 시작 위치는 `B + 5 + N + D`다. 예를 들어 `virtual-axis-0`은 이름이 14바이트이므로 데이터는 블록 시작에서 19바이트 뒤에 위치한다. [Drive 표준 변수](ADR-013-drive-model-interface.md)를 패딩 없이 배치하면 입력 블록은 136바이트(19 + 117), 출력 블록은 38바이트(19 + 19)다.

위 DT Demo 예시에서 실린더 블록은 방향별로 각각 14바이트(5 + 7 + 2)다. WD는 헤더에 한 번만 포함하며 `payload_length`에는 포함하지 않는다.

| 메시지 | 페이로드 계산 | 페이로드 (바이트) | 헤더 포함 (바이트) |
| --- | --- | ---: | ---: |
| `MODEL_INPUTS` | 3 × 136 + 2 × 14 | 436 | 462 |
| `MODEL_OUTPUTS` | 3 × 38 + 2 × 14 | 142 | 168 |

### Interface Type 코드 체계

`interface_type`은 동작 모델이 제공하는 표준 입출력 계약을 식별하는 UInt16 값이다. 수신 측은 `instance_name`으로 인스턴스를 찾고, 해당 인스턴스에 설정한 계약과 `interface_type`을 대조한다. 제조사나 FMU 파일이 달라도 동일한 계약을 충족하면 같은 코드를 사용한다. 공통 헤더의 `message_type`은 패킷의 용도를 구분하므로 두 필드의 코드 공간은 독립적이다.

| 코드 범위 (양 끝 포함) | 분류 |
| --- | --- |
| `0x0000` | 예약 |
| `0x0001` ~ `0x00FF` | Motor Controller |
| `0x0100` ~ `0x01FF` | Pneumatic Actuator |
| `0x0200` ~ `0x02FF` | Signal Processing |
| `0x0300` ~ `0xFFFF` | 향후 확장 |

| 할당 코드 | 전송 바이트 | 표준 인터페이스 | 적용 대상 |
| --- | --- | --- | --- |
| `0x0001` | `01 00` | [CiA 402 Drive](ADR-013-drive-model-interface.md) | F-KR CMMT 직선축·회전축 및 같은 계약을 충족하는 Drive 모델 또는 Wrapper |
| `0x0101` | `01 01` | Double Acting Cylinder | 복동 실린더 |
| `0x0201` | `01 02` | Analog Delay | 아날로그 지연 모델 |

분류별 범위와 현재 할당된 코드를 구분한다. 인터페이스 코드 할당만으로 개별 FMU의 M3 연동 검증이 완료되지는 않는다.

### 세션 내 고정 순서와 오프셋 재사용

이름 길이는 인스턴스마다 다를 수 있다. **한 세션에서 각 방향의 인스턴스 배치 순서는 고정한다.** 같은 이름의 입력과 출력도 데이터 길이가 다를 수 있으므로 오프셋은 방향별로 관리한다.

1. 송신 측은 세션 초기화 시 전체 크기와 인스턴스별 데이터 시작 위치를 계산한다. 버퍼를 미리 할당하고 이름·인터페이스 종류·길이를 기록한다.
2. 수신 측은 이름으로 인스턴스를 연결하고 인터페이스 종류, 길이 및 전체 배치를 검증한 뒤 데이터 위치를 보관한다. EtherCAT 버스 순서로 연결 대상을 추론하지 않는다.
3. 주기 처리에서는 버퍼와 검증된 오프셋을 재사용한다. 매번 이름으로 대상을 검색하거나 버퍼를 동적으로 할당하지 않는다. 수신한 이미지가 세션 배치와 일치하지 않으면 이전 오프셋으로 데이터를 적용하지 않는다.
4. 새 세션에서는 이전 배치를 폐기하고 다시 계산·검증한다. 세션 전환 시에도 같은 검증을 적용한다.

### 패킷 구성과 버퍼 갱신

- 한 방향의 이미지에 공통 헤더와 모든 동작 모델 인스턴스의 데이터를 담는다. 같은 이미지의 인스턴스는 Session ID와 Sequence Number를 공유한다.
- 기본 전송 단위는 이미지 하나당 UDP 데이터그램 하나다. 경로 MTU를 초과할 경우 IP 단편화를 피하도록 송신 측이 이미지를 나눠 보낸다. 분할 기준과 재조립 형식은 별도로 정한다.
- 수신 측은 동일 이미지의 모든 데이터가 유효할 때만 해당 방향의 버퍼 전체를 갱신한다. 일부만 도착하거나 패킷이 유실되면 기존의 완전한 이미지를 유지한다. 서로 다른 주기·Step의 부분 데이터를 섞지 않는다. 더 최신의 완전한 이미지가 도착하면 누락된 이전 이미지를 기다리지 않는다.
- 개별 Drive의 Fault는 해당 축 Statusword에 반영한다. 유효한 Fault 피드백도 전체 이미지와 함께 갱신한다. 한 모델의 계산 실패가 다른 장치의 피드백까지 중단시키지 않도록 하는 장애 격리 정책은 별도 검토한다.

- EtherCAT 응답 경로는 Omniverse의 수신 확인이나 계산 완료를 기다리지 않는다. 이전 명령에 대한 결과가 없어도 다음 주기의 입력 전달을 계속한다.
- Soft ESC는 방향별로 최신 유효 이미지를 유지한다. 미처리 명령을 쌓거나 명령 이력을 순서대로 재생하지 않는다. 운전 명령 수락, PP Ack 및 목표 도달은 동작 모델이 판단한다. 전송 성공이나 기존 상태의 반복 반환으로 Ack를 만들지 않는다.
- 응답 사이에 여러 결과가 도착하면 가장 최근의 유효한 모델 상태를 사용한다. 이전 세션 또는 더 오래된 결과로 상태를 되돌리지 않는다. 지연 중에는 서로 다른 계산 시점의 값들을 섞거나 위치를 임의로 추정하지 않는다.
- EtherCAT 주기와 Omniverse의 Simulation Step은 독립적이다. Soft ESC는 Time Gear에 맞춰 입력 전송 주기나 운전 지령의 물리량을 바꾸지 않는다.

### 정상 교환과 지연 예시

아래에서 C(N)은 N 주기의 전체 입력 이미지, S(N)은 C(N)을 반영한 전체 출력 이미지다. 최초 유효 상태를 받은 이후의 예시다.

| EtherCAT 주기 | Omniverse로 전달 | 응답 구성 시점까지 새로 받은 상태 | Motion Server에 반환 |
| --- | --- | --- | --- |
| N | C(N) | S(N−1) | S(N−1) |
| N+1 | C(N+1) | S(N) | S(N) |
| N+2 | C(N+2) | 없음 | S(N) 유지 |
| N+3 | C(N+3) | 없음 | S(N) 유지 |
| N+4 | C(N+4) | S(N+2), S(N+3) | S(N+3) |

### 유효성 및 경계

양방향에서 주기 데이터의 유효성 검사와 WD 갱신을 구분한다. Watchdog 만료 및 재연결 시에는 아래 세션 정책을 적용한다. 이전 세션의 상태를 초기값으로 사용하지 않는다.

양쪽은 최신 유효 이미지로 교환하며 Omniverse가 모든 입력을 FIFO로 처리할 필요는 없다. Soft ESC의 CiA 402 공통 어댑터만 [ADR-013](ADR-013-drive-model-interface.md)에 따라 축별 Fault Reset B7과 Homing Referenced B15의 유지 시간을 보완한다. 통신 모듈은 이 비트들을 해석하지 않는다. Remote I/O의 순간 펄스와 모든 중간 지령의 관측은 보장하지 않는다. Remote I/O의 내부 계산 주기는 별도로 정한다.

## 통신 세션 초기화 및 재연결

### Soft ESC의 내부 통신 상태

통신 상태는 패킷의 메시지 타입, EtherCAT AL 상태, 축의 CiA 402 상태와 독립적으로 관리한다.

| 상태 | 의미 | 전이 조건 |
| --- | --- | --- |
| `DISCONNECTED` | 유효한 세션 없음 | Soft ESC가 새 Session ID를 생성하고 세션 수립을 시작하면 `INITIALIZING` |
| `INITIALIZING` | 요청 및 모델 구성 확인 중 | 현재 요청의 `SESSION_ESTABLISHED` 수신 시 `READY`, `SESSION_REJECTED` 수신 시 `FAULT` |
| `READY` | 세션 수립 완료, 최초 유효 피드백 대기 | 현재 세션의 완전하고 유효한 첫 `MODEL_OUTPUTS` 수신 시 `ACTIVE`, 최초 출력 대기 만료 시 `FAULT` |
| `ACTIVE` | 정상 주기 데이터 교환 | 일시적인 유실에는 직전 유효 출력을 유지하며 Watchdog 만료 시 `FAULT` |
| `FAULT` | 통신 장애 또는 구성 불일치 | 자동 재시도 가능 시 새 Session ID로 `INITIALIZING`. 구성 오류는 수정·재기동까지 유지 |

`SESSION_ESTABLISHED`는 Omniverse가 보내는 성공 응답이다. 이 메시지만으로 첫 모델 피드백을 확인하거나 운전을 허용하지 않는다. `ACTIVE`는 통신 상태만 나타내며 축 Enable이나 장애 이전 운전의 재개를 뜻하지 않는다.

### 세션 수립 절차

1. 두 프로그램의 실행 순서는 자유롭다. Omniverse는 요청을 기다리고 Soft ESC가 `SESSION_REQ`를 보낸다. 응답이 없으면 같은 수립 요청을 일정 간격으로 재시도한다. 주기 데이터는 재전송하지 않는다.
2. Omniverse는 프로토콜 버전과 요청한 인스턴스 전체의 이름·중복 여부, 인터페이스 종류 및 입력·출력 길이를 검증한다. Omniverse에만 있는 추가 모델은 제외한다. 구성이 맞지 않으면 `SESSION_REJECTED`로 응답한다. Soft ESC는 진단을 기록하고 운전을 차단한다.
3. 구성이 일치하면 필수 모델의 준비를 기다린다. 인스턴스 매핑과 버퍼 준비까지 끝나면 요청의 Session ID로 `SESSION_ESTABLISHED`를 반환한다. 응답 유실로 같은 요청을 다시 받아도 모델을 중복 초기화하지 않는다.

### 세션 경합과 지연 요청

Omniverse는 세션을 해제한 시점부터 실제 시간 **10초** 동안 종료된 Session ID를 보관한다. 이 기간에 같은 ID의 `SESSION_REQ`가 도착하면 다른 세션의 유무와 관계없이 응답 없이 폐기한다. 다른 ID의 신규 연결은 10초를 기다릴 필요가 없다. 별도 종료 메시지는 추가하지 않는다.

그 밖의 요청은 다음과 같이 처리한다. 수립 성공 후 첫 입력을 기다리는 동안에도 해당 세션을 유지한다.

| 기존 세션 | 수신한 `SESSION_REQ` | 처리 |
| --- | --- | --- |
| 없음 | 신규 ID | 구성 검증 후 수립 절차를 진행한다. |
| 있음 | 같은 ID, 같은 구성 | `SESSION_ESTABLISHED`를 다시 보낸다. 모델, 최초 대기 시간과 WD 상태를 유지한다. |
| 있음 | 같은 ID, 다른 구성 | 변경 요청을 거부하고 기존 구성을 유지한다. |
| 있음 | 다른 ID | `SESSION_BUSY`로 거부한다. Soft ESC는 기존 재연결 간격에 따라 재시도한다. |

구성 비교에는 요청한 인스턴스의 이름과 순서, 인터페이스 종류, 양방향 데이터 길이를 사용한다. 재전송에 따른 송신 순번 차이는 구성 변경으로 보지 않는다.

### 최초 데이터 교환 — Omniverse 출력 우선 (방안 B)

최초 연결과 재연결에서 같은 순서를 적용한다. **Soft ESC는 현재 세션의 첫 유효 출력을 확인하기 전까지 `MODEL_INPUTS`를 보내지 않는다.** 이 규칙은 외부 동작 모델 통신에 적용한다. EtherCAT 프레임 응답은 모델 출력을 기다리지 않는다.

| 순서 | 통신 방향·메시지 | 처리 |
| --- | --- | --- |
| 1 | Soft ESC → Omniverse · `SESSION_REQ` | 요청 대상의 이름과 입출력 계약을 전달한다. 운전 지령은 포함하지 않는다. |
| 2 | Omniverse → Soft ESC · `SESSION_ESTABLISHED` | Omniverse는 성공 응답을 처음 송신할 때 첫 입력 대기를 시작한다. Soft ESC는 해당 응답을 처음 수락할 때 `READY`로 전환하고 첫 출력 대기를 시작한다. 각자 5,000 ms를 적용한다. |
| 3 | Omniverse → Soft ESC · `MODEL_OUTPUTS` | Omniverse는 첫 입력을 기다리지 않고 현재 모델 상태를 완전한 출력 이미지로 주기 송신한다. 첫 유효 입력 전에는 WD를 0으로 유지한다. |
| 4 | Soft ESC 내부 처리 | 현재 세션의 첫 유효 출력 전체를 검증하고 상태를 확인해 장치별 정책에 따라 OD에 반영한다. `ACTIVE`로 전환해 최초 출력 대기를 종료한다. |
| 5 | Soft ESC → Omniverse · `MODEL_INPUTS` | Soft ESC가 첫 입력(WD 1)을 송신하면서 반환 WD 감시를 시작한다. |
| 6 | Omniverse 내부 처리 | 첫 유효 입력을 수락하면서 최초 입력 대기를 종료하고 입력 WD 감시를 시작한다. |
| 7 | Omniverse → Soft ESC · `MODEL_OUTPUTS` | WD 1이 마지막 유효 입력이면 WD 2를 반환한다. Soft ESC는 반환 WD의 진행을 확인하면 감시 기준 시각을 갱신한다. |

- `READY`에서는 임의 초기값이나 이전 세션의 입력 이미지를 보내지 않는다. 최초 출력이 유실되면 이후 도착한 유효한 새 출력으로 진행한다. 같은 세션의 수립 성공 응답을 중복 수신해도 대기 시간을 연장하지 않는다.
- 첫 유효 출력은 현재 Session ID와 일치하고 요청한 인스턴스 전체의 이름·종류·길이·배치 검증을 통과해야 한다. 이전 세션 데이터나 불완전한 이미지는 `ACTIVE` 전환 조건을 충족하지 않는다. 기본 5,000 ms 안에 유효 출력이 없으면 세션을 무효화하고 재연결한다.
- 재연결 시 첫 피드백을 받았다는 사실만으로 가상축의 통신 Fault를 해제하지 않는다. 축과 Remote I/O에는 아래 장치별 복구 정책을 적용한다.

### 장애 및 재연결

- Watchdog이 만료되면 기존 세션을 무효화한다. 네트워크 복구 또는 상대 재시작 후 Soft ESC가 새 Session ID로 자동 재연결을 시도하고 구성과 첫 피드백을 다시 검증한다. Soft ESC 자체가 재시작할 때도 새 ID를 사용한다.
- 지연된 이전 요청으로 활성 세션을 교체하지 않는다. 이전 세션의 응답, 명령, 버퍼와 오프셋을 재사용하지 않는다. 중복된 성공 응답만으로 이미 진행 중인 세션을 초기화하지 않는다.
- 통신 세션과 동작 모델의 생명주기를 분리한다. 단순 통신 단절·재연결로 FMU를 재생성하지 않는다. 모델이 유지된 경우 Omniverse에서 현재 상태를 다시 받아 확인한다. 모델이 재생성된 경우 별도 상태 재동기화가 필요하다.
- 통신은 자동 복구한다. 가상축의 장애 전 운전은 자동 재개하지 않는다. 사용자가 복구 상태를 확인하고 필요한 Enable과 새 운전 명령을 명시적으로 내려야 한다. Remote I/O는 아래 최신 출력 즉시 적용 원칙을 따른다. 기존 [장애 복구 설계](ADR-008-diagnostic-fault.md)의 축 Fault Reset과 통신 재연결을 구분한다.

Soft ESC의 재동기화 세부 절차는 후속 결정 사항이다. Omniverse 자체의 장애 시 동작은 별도 책임이다.

### 양측의 최초 데이터 대기와 Watchdog 시작 시점

양쪽은 각자의 로컬 시계로 실제 경과 시간을 측정한다. EtherCAT 주기 수와 Time Gear는 판정에 사용하지 않는다. 성공 응답의 송신과 수락 사이에 지연이 있을 수 있으므로 양측의 대기 시작 시각은 서로 다를 수 있다.

| 감시 주체 | 대상 | 시작 시점 | 기본값 | 만료 시 처리 |
| --- | --- | --- | ---: | --- |
| Soft ESC | 첫 출력 대기 | 현재 세션의 `SESSION_ESTABLISHED` 최초 수락 | 5,000 ms | 첫 유효 `MODEL_OUTPUTS`가 없으면 세션을 폐기하고 재연결한다. |
| Omniverse | 첫 입력 대기 | 현재 세션의 `SESSION_ESTABLISHED` 최초 송신 | 5,000 ms | 첫 유효 `MODEL_INPUTS`가 없으면 주기 출력을 중단하고 세션을 해제해 새 요청을 받을 수 있게 한다. |
| Soft ESC | 반환 WD | 첫 `MODEL_INPUTS` 송신 | 500 ms | 반환 WD가 진행하지 않으면 `FAULT`로 전환해 세션을 무효화하고 주기 송신을 중단한다. 장치별 장애 정책을 적용한다. |
| Omniverse | 입력 WD | 첫 유효 `MODEL_INPUTS` 수신 | 500 ms | 입력 WD가 진행하지 않으면 세션을 무효화하고 주기 송신을 중단한다. |

- Soft ESC는 첫 유효 출력 수락 시 출력 대기를 끝낸다. 이때 받은 WD 0은 초기 피드백이다. 첫 입력 송신 후 반환 WD가 계속 0이면 출력 순번이 증가해도 500 ms 감시가 만료된다. Soft ESC가 다음 입력을 송신해도 감시 시각은 갱신되지 않는다.
- 첫 입력 패킷이 유실되면 Omniverse는 이후 도착한 첫 유효 입력으로 감시를 시작한다. 특정 WD 값(1 또는 2)의 도착을 기다리지 않는다. 두 방향의 송신은 서로의 응답을 기다리지 않는다.
- 같은 세션의 수립 요청 재시도·성공 응답 재송신은 최초 대기나 WD 감시를 다시 시작하지 않는다. 이전 세션의 데이터, 중복·역순·불완전한 이미지는 대기 종료나 WD 갱신의 근거가 되지 않는다.

#### Soft ESC의 요청과 재연결

| 상태·상황 | 기준 시점 | 기본값 | 처리 |
| --- | --- | ---: | --- |
| `INITIALIZING`에서 응답 없음 | 직전 `SESSION_REQ` 송신 | 1,000 ms | 현재 Session ID로 요청을 반복한다. 성공 응답을 수락하기 전에는 Soft ESC의 첫 출력 대기 시간이 흐르지 않는다. |
| 자동 재연결 | 재시도 가능한 장애 발생 | 1,000 ms | 새 Session ID로 수립을 다시 시도한다. 응답이 없는 동안은 동일 요청의 재시도 규칙을 따른다. |

#### 자동 재시도 범위

| 원인 | 자동 재시도 | 처리 |
| --- | --- | --- |
| 응답 없음, 최초 출력 대기 만료, Watchdog 만료 | 허용 | 위 상태별 규칙을 따른다. |
| `SESSION_BUSY` (0x0007) | 허용 | 기존 활성 세션을 강제로 교체하지 않고 재연결 간격 후 다시 시도한다. |
| `VERSION_MISMATCH`, `INSTANCE_NOT_FOUND`, `INTERFACE_MISMATCH` (0x0001~0x0003) | 중단 | 거부 사유를 진단에 기록한다. 구성 또는 버전을 수정하고 재기동한다. |
| `INPUT_LENGTH_MISMATCH`, `OUTPUT_LENGTH_MISMATCH`, `DUPLICATE_INSTANCE` (0x0004~0x0006) | 중단 | 길이 또는 이름 설정을 수정하고 재기동한다. |

자동 재시도가 허용된 경우 횟수 제한은 없다. 수립 요청의 재시도 중에도 지난 주기의 `MODEL_INPUTS`와 `MODEL_OUTPUTS`를 재전송하지 않는다. 통신이 복구된 뒤에는 가상축과 Remote I/O의 복구 정책을 각각 따른다.

#### M3 외부 모델 통신 설정 예시

```ini
# External model endpoint (example)
DEVICE_SIMULATOR_MODEL_HOST=192.168.5.100
DEVICE_SIMULATOR_MODEL_PORT=16000

# Timeout and retry interval (ms)
DEVICE_SIMULATOR_MODEL_WATCHDOG_MS=500
DEVICE_SIMULATOR_MODEL_INITIAL_TIMEOUT_MS=5000
DEVICE_SIMULATOR_MODEL_RETRY_INTERVAL_MS=1000
```

주소와 포트는 예시다. Soft ESC의 `DEVICE_SIMULATOR_MODEL_INITIAL_TIMEOUT_MS`는 첫 출력 대기, `DEVICE_SIMULATOR_MODEL_WATCHDOG_MS`는 첫 입력 송신 이후 반환 WD 감시에 사용한다. `DEVICE_SIMULATOR_MODEL_RETRY_INTERVAL_MS`를 최초 요청 재시도와 장애 후 재연결에 공통으로 사용한다. 기존 `DEVICE_SIMULATOR_MODEL_TIMEOUT_MS`는 로컬 Model Host의 IPC 시간 제한이며 M3 UDP Watchdog과 독립적이다. 위 설정은 M3 설계에 해당하며 현행 운영 설정에는 적용하지 않았다.

## Soft ESC의 Watchdog 만료와 장치별 복구

**통신 복구 후 가상축은 Fault를 유지하고, Remote I/O는 최신 유효 DO·AO를 즉시 적용한다.** 이 결정은 Soft ESC가 수신하는 `MODEL_OUTPUTS`와 해당 세션의 가상장치에 적용한다. Omniverse 내부의 장애 처리와 실제 장비의 운전 정책은 범위에서 제외한다.

### 감시와 만료

- 정상 교환 중 Soft ESC는 새 유효 출력의 반환 WD를 감시한다. 출력 순번만 증가하고 반환 WD가 정체돼도 Timeout을 검출한다.
- 만료 전의 일시적 누락은 직전 유효 출력 전체를 유지한다. 만료 시 통신 상태를 `FAULT`로 전환하고 기존 세션을 무효화한다. 해당 세션의 모든 가상장치를 대상으로 내부 Diagnostic에 원인과 피드백 무효 상태를 기록한다.
- EtherCAT 통신 자체가 정상이라면 Slave 실행과 기존 AL 상태, PDO·SDO 응답 및 정상 WKC를 유지한다. WKC가 정상이어도 모델 피드백이 유효하다는 보장은 없다.
- 새 Session ID로 자동 재연결하고 구성을 재검증한다. `SESSION_ESTABLISHED` 수신만으로 복구하지 않는다. 새 세션의 첫 유효 `MODEL_OUTPUTS`를 확인해 `ACTIVE`로 전환한 뒤 아래 장치별 정책을 적용한다. 장애 중 받은 명령을 순서대로 재생하지 않는다.

### 가상축

| 항목 | Watchdog 만료 후 처리 |
| --- | --- |
| Controlword, Mode Request, Target Position, Target Velocity | EtherCAT 수신은 유지하고 기존 세션의 모델 입력 송신을 중단한다. 이미 수락한 운전의 취소는 동작 모델 측에서 처리한다. |
| Statusword (0x6041) | Soft ESC가 통신 장애에 따른 Fault를 합성한다. PDO와 SDO가 같은 상태를 반환한다. |
| Mode Display, Actual Position, Actual Velocity | 마지막 유효 관측값을 보관한다. 속도를 임의로 0으로 만들지 않는다. 보관값으로 현재 위치나 정지 여부를 확정할 수 없다. |
| SDO | Identity, PDO 매핑, Soft ESC가 관리하는 파라미터와 Statusword를 읽을 수 있다. 모델 실시간 조회나 적용이 필요한 요청은 SDO Abort로 처리한다. |
| Fault Reset | 장애 중에는 해제하지 않는다. B7 유지 상태와 대기 요청을 폐기한다. 장애 중 받은 Reset을 복구 시 재생하지 않는다. |

Statusword의 드라이브 상태를 Fault로 변경하고 B10 Target Reached와 B12 Set-point Acknowledge를 해제한다. B7 Warning, B8 Moving, B11 Internal Limit Active, B15 Referenced는 마지막 유효 상태를 유지한다. B8과 B15도 장애 직전의 값이다. F-KR 상태 표현에서는 `(SW & 0x006F) == 0x0008`이어야 하며 B10과 B12는 모두 0이어야 한다.

기존 RF-018의 로컬 Host 장애 처리식 `(SW & ~0x106F) | 0x0008`은 B10을 유지한다. M3 구현에서는 B10까지 명시적으로 지우도록 검증한다. 이 차이는 기존 시험의 완료 판정에 영향을 주지 않는다.

복구 후 현재 모델의 위치·상태를 다시 확인한다. 통신이 정상화되어도 축의 합성 Fault를 자동 해제하지 않는다. 모델이 재생성되면 별도 상태 재동기화를 거친다. 복구 조건을 만족한 뒤 사용자가 새 Fault Reset, Switched On 준비, 명시적 Servo On, 새 운전 명령 순서로 재개한다. 통신 장애만 해소됐다는 이유로 모델 자체 Fault를 지우지 않는다. 새 세션의 `ACTIVE`부터 가상축 입력도 최신 OD에 따라 전송한다. 복구를 위해 Soft ESC가 임의의 Disable, 모드 전환, 목표 위치·속도를 만들어 보내지 않는다. 장애 이후 동작 모델 측에서 기존 운전 취소와 새 Reset 전 운전 명령 무시를 보장해야 한다. Soft ESC의 합성 Fault만으로는 이를 보장할 수 없다. 구체적인 모델 측 구현과 재동기화는 별도 검토한다.

### Remote I/O

| 항목 | Watchdog 만료 후 처리 | 새 세션 복구 후 처리 |
| --- | --- | --- |
| DI·AI | 마지막 유효값을 유지한다. | 새 유효 모델 출력으로 갱신한다. |
| DO·AO | Master 지령을 계속 수신하되 모델 전달은 차단한다. | 현재 유효한 최신 출력값을 첫 전달 가능한 입력 이미지에 포함한다. |
| CPX | Identity, 모듈 구성과 기존 기본 진단 상태를 유지한다. | 기존 채널 바인딩을 사용한다. |

Omniverse와의 UDP 세션이 무효인 동안에는 OFF/0을 포함한 주기 입력을 송신하지 않는다. 재연결 시점에도 OP를 벗어나 있거나 OP 복귀 후 유효한 출력이 없는 station에는 위의 OFF/0 규칙을 적용한다.

**최신 출력 즉시 적용(방안 A)** — 별도의 I/O Reset이나 복구 후 출력값 변경을 기다리지 않는다. 재연결 시 폐기하는 이전 세션의 UDP 버퍼와 현재 EtherCAT에서 유효한 DO·AO를 구분한다. 유효한 최신 출력은 장애 전과 같은 값이더라도 적용한다. 이전 세션의 저장 패킷으로 출력을 대신하지 않는다.

예를 들어 장애 중 실린더 지령이 전진에서 후진으로 바뀌면 DO는 변경을 수신하고 DI는 마지막 센서값을 유지한다. 복구 후 후진 지령이 여전히 유효하면 그 지령을 즉시 전달한다. **가상축이 Fault Reset을 기다리는 동안에도 실린더가 움직일 수 있다.** 센서값은 실제로 수신한 새 모델 피드백에 따라 갱신한다.

모델 통신 장애만으로 CPX 모듈·채널 오류나 Emergency를 생성하지 않는다. `0x1001`과 `0x6102`에 통신 장애를 추가하지 않는다. Remote I/O만 사용하는 경우 Master가 WKC와 유지된 DI·AI만으로 모델 장애를 판별하지 못할 수 있다.

### 검증 범위

- 실린더 4가지 DO 조합과 양끝 센서 순서, 지연 모델의 음수·0·양수 전달을 대조한다. 한 station만 OP 이탈 시 해당 DO·AO의 OFF/0 전환, 다른 station의 독립성, 모델 계산 지속, 복귀 후 첫 유효 RxPDO 및 UDP 재연결과의 조합을 검증한다.

- 동일 요청 재전송, 같은 ID의 구성 변경과 다른 ID의 경합을 구분한다. 종료 후 10초 이내의 지연 요청은 폐기하고, 그 사이 다른 ID로 수립한 세션과 타이머가 영향을 받지 않는지 확인한다.

- 다섯 메시지의 헤더 길이 26, WD 오프셋 24와 Little Endian 표현(`0x1234` → `34 12`), 페이로드 시작 오프셋 26, 선언한 길이와 실제 메시지 길이를 대조한다.
- 첫 출력만 도착하고 첫 입력이 모두 유실되는 경우 Soft ESC는 첫 송신 후 500 ms에, Omniverse는 수립 성공 응답 최초 송신 후 5,000 ms에 각각 만료되는지 확인한다. 첫 입력 한 건만 유실된 경우 다음 유효 입력으로 감시가 시작되는지, 중복 수립 메시지로 타이머가 연장되지 않는지도 확인한다.
- 초기 출력 0, 첫 입력 1, 해당 입력에 대한 반환 2, 입력 없이 출력 순번만 바뀌는 경우, 누락에 따른 건너뜀, 65535 → 0 순환과 재연결 초기화를 구별한다. 정상 교환에서 Time Gear를 바꿔도 양쪽 모두 실제 경과 시간 500 ms를 기준으로 만료하는지 확인한다.

기존 [RF-013 혼합 Host 장애 시험](../Validation/RF-013-host-recovery-20261126.md)과 [RF-018](../RF/RF-018-diagnostic-fault.md)은 로컬 실행 경로의 근거다. M3의 UDP 재연결과 장치별 복구는 별도 검증 대상이다. 최초 연결과 재연결 모두에서 첫 유효 출력 전에는 입력 전송이 없고 첫 패킷 유실 후에도 다음 유효 출력으로 교환을 시작하는지 확인한다. 양방향 속도 차이, 각 방향의 단절, 입력 정체 중 출력 순번만 증가하는 경우, 세션 무효화 후 주기 송신 중단 및 재연결 시 지령 재생 방지를 확인한다.

## 단일 축 PP에서의 책임 분담

1. Motion Server가 EtherCAT을 통해 목표 위치, 프로파일 속도·가감속과 Controlword를 전달한다. Soft ESC가 PDO·SDO로 구성된 장치 OD를 읽고 공통 모델 입력으로 변환한다.
2. 동작 모델이 명령 수락 조건과 New Set-point를 확인한다. 수락한 이동에 사용할 목표와 프로파일을 보관하고 시뮬레이션 시간에 따라 운동을 계산한다. OD 쓰기 성공과 드라이브의 이동 수락은 별도 사건이다.
3. 동작 모델이 수락·운전·도달·Fault 상태와 위치·속도를 반환한다. 공통 어댑터는 이 결과를 출력 버퍼에 반영하고 이후 EtherCAT 주기에서 같은 축의 Statusword, Mode Display, Actual Position, Actual Velocity로 제공한다. Master가 기존 피드백 경로로 완료를 확인한다.
4. 연결이 끊기거나 모델이 멈추면 EtherCAT 통신 상태와 모델 피드백 유효성을 구분한다. 이전 세션의 결과를 새 피드백으로 적용하지 않는다. 복구 후 중단된 이동을 자동 재개하지 않는다.

## 운전 모드와 시간

- **DT Only**에서는 가상장치에, **Sync**에서는 실제·가상 장치 쌍에 동일한 논리 지령을 보낸다. 두 경우 모두 가상축은 독립적으로 동작한다. 실축 위치로 가상축 또는 기구 모델을 덮어쓰거나 Sync 전용 CSP 추종으로 전환하지 않는다.
- Soft ESC와 동작 모델에는 DT Only / Sync를 전달하지 않는다. PP와 같은 CiA 402 운전 모드는 기존 장치 지령에 포함한다.
- **Time Gear 설정은 추후 검토한다.** 설정 주체, 전달 경로, 적용 결과 확인 방법과 모드별 배율 정책은 미정이다. Orchestrator와 Omniverse의 직접 연결 여부 및 Soft ESC의 설정 중계 여부도 열어 둔다. 주기 데이터 전송 방식의 결정은 Time Gear 설정 경로를 정하지 않는다.
- EtherCAT 주기, Watchdog 및 모델 통신 Timeout은 실제 경과 시간을 따른다. Omniverse가 `g = Δt_sim / Δt_wall`에 맞춰 FMU, Wrapper 및 연결된 물리 계산의 시간을 조율한다. 3배속이면 실시간 10 ms 동안 모델 시간 30 ms를 진행하는 것이 목표다. EtherCAT 주기나 전체 Recipe 소요 시간에 같은 비율을 보장하지 않는다.
- 충돌 검출·해소와 실제 장비 Fault 표시 정보는 Orchestrator와 Omniverse가 교환한다. 실제 장비의 정지·복구 판단은 상위 제어 경로에 둔다.

## 기존 결정과의 관계

| 결정 | M3 적용 방식 |
| --- | --- |
| [ADR-001](ADR-001-system-architecture.md), [ADR-003](ADR-003-model-interface.md) | 가상 장치와 기능 모델의 구성은 유지한다. M3 외부 모델 경로에서는 로컬 Host의 FMU 직접 실행을 외부 실행으로 대체한다. |
| [ADR-007](ADR-007-cia402-profile-adapters.md) | 모델별 어댑터를 프로파일별 공통 구현으로 대체하고 제조사별 차이를 동작 모델 측으로 옮긴다. |
| [ADR-009](ADR-009-product-scope-and-boundaries.md) | Soft ESC는 독립 패키지로 유지한다. 외부 모델 통신을 제품 책임에 포함한다. M3에서 모델 계산을 받으려면 연결된 실행 환경이 필요하다. DT Demo 정책 및 특정 렌더러 제어는 외부 책임으로 유지한다. |
| [ADR-011](ADR-011-v1-maintenance-policy.md) | 이번 결정은 M3 설계에 적용한다. 기존 릴리즈의 유지보수 방침과 완료된 RF의 판정은 유지한다. |

현행 구현의 근거는 [RF-013](../RF/RF-013-virtual-io.md), [RF-014](../RF/RF-014-dynamic-pdo-mapping.md), [RF-015](../RF/RF-015-axis-model-semantics.md), [RF-017](../RF/RF-017-copley-fmu.md), [RF-018](../RF/RF-018-diagnostic-fault.md), [RF-022](../RF/RF-022-f-kr-cmmt-fmu.md)에 있다. Drive 공통 입출력은 [ADR-013](ADR-013-drive-model-interface.md), 검증 순서는 [프로젝트 계획](../project-plan.md)을 따른다.
