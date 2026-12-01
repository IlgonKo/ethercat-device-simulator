# TD-002 시간 처리 수정 검증 — 2026-12-01

- 문서 구분: **검증 기록**
- 대상: [TD-002](../../TD/TD-002-io-fmu-time-drift.md)
- 기준: Linux SSH 작업 공간, main 3e058ba 이후 TD-002 변경. 기존 RF-023 작업 트리는 보존했다.
- 결과: **구현·자동 검증·운영 적용 완료**. [기계 판독 결과](summary-20261201.json)

## 구현과 유지 정책

- IO 어댑터만 Fmi3Runner(fixed_step=.008)를 사용한다. 완료된 정수 스텝 수에서 (n+1) × 0.008로 다음 시각을 계산한다.
- 네이티브 FMU에는 현재 시각과 다음 시각 − 현재 시각을 전달한다. 이는 고정 8ms 경계의 부동소수점 표현 차이만 반영하며 계산 주기 변경이나 wall-clock 보정이 아니다.
- 스케줄러의 steps × DT와 동일한 계산 규칙이다. 기존 시간 불일치 검사/허용치는 유지하며, 외부 시간을 무조건 덮어쓰지 않는다.
- doStep 성공 후에만 실행기 시간/카운터가 진행한다. 예외·event·terminate·early-return 실패 시 진행하지 않는다.
- 스케줄러의 완료 스텝은 기존대로 출력 게시 성공 후에만 증가한다. doStep 성공 후 출력 읽기가 실패한 경우 네이티브 계산을 되돌리지 않으며, 출력/스케줄러 카운터를 보존하고 해당 모델을 Fault로 래치한다. 자동 재시도·재개는 없다.
- 입력 station 의존성, 일시정지 시 시간 유지, 재개 시 따라잡기 없음, 중첩 계산 금지, 모델별 독립성, 모델 Fault/Host timeout 정책을 변경하지 않았다.
- F-KR/Copley 축은 fixed_step=None 기본 경로로 기존 가변 dt와 time + dt 계산·네이티브 전달값을 유지한다.
- 네이티브 reset 시험은 FMU 자체 버퍼 초기화를 확인한다. 제품 복구는 새 인스턴스 생성이며 내부 runner.time만 수동 변경하여 재사용하는 시험을 제거했다.

## 시험 구성

1. tests/unit/test_io_time.py
   - 원래 누적 덧셈을 재현해 4,422,677스텝 경계에서 실패함을 확인.
   - 수정 어댑터/실행기와 네이티브 계약 검사 대역으로 450만 스텝 실행. 매 스텝 시작/종료 연속성 및 출력 확인.
   - 10시간 도달 후 이전/미래 스텝 및 NaN 시간 거부, 독립 시계·정지/재개, 계산 실패 시 시간 유지, 잘못된 고정 dt 거부, 가변 dt 호환성.
2. tests/integration/test_io_fmu.py
   - 실제 실린더/아날로그 FMU의 IO·지연·다중 station·독립 인스턴스·일시정지/재개.
   - 실제 FMU wrapper의 doStep/출력 읽기에 각각 오류를 주입: 마지막 출력 보존, Fault 래치, 내부 진단, 다른 모델 지속.
3. tests/integration/test_io_time_long.py
   - 실제 실린더 및 아날로그 네이티브 FMU 각각 450만 스텝(모델 시간 10시간).
   - 실린더는 1,000스텝마다 방향 전환하며 끝단 센서 확인. 아날로그는 매 스텝 signed Int16 변화와 16ms 지연 반환값 확인.
   - 매 50,000스텝과 기존 오류 경계 전후에서 FMU의 time 출력과 실행기 시간 비교.
   - 실제 FMU를 계산하지만 wall-clock 대기 없는 가속 시험이다. 10시간 물리 EtherCAT 운전 시험과 구분한다.
4. 전체 단위 시험, F-KR 선형/회전 및 Copley 실제 FMU 회귀, Docker 빌드에 포함된 CTest·매핑·저장/복원·IPC/IO 시험.

## 재실행

저장소 루트와 FMI 의존성이 준비된 Linux 환경에서:

~~~bash
PYTHONPATH=src:. python3 -m unittest tests.unit.test_io_time -v

PYTHONPATH=src:. IO_TEST_FMU_DIR=model_artifacts python3 -m unittest tests.integration.test_io_fmu -v

PYTHONPATH=src:. TD002_LONG_FMU=1 IO_TEST_FMU_DIR=model_artifacts python3 -m unittest tests.integration.test_io_time_long -v
~~~

장시간 시험은 명시적으로 선택하는 시험이다. 기본 Docker 빌드에는 결정적 450만 스텝 회귀와 일반 실제 FMU 시험이 포함된다.

## 자동 검증 시점의 적용 범위

자동 검증 단계에서는 운영 컨테이너, Motion Server, .env, state와 FMU 원본 파일을 변경하지 않았다. 이후 운영 적용은 아래에 별도로 기록한다. 새 이미지 생성은 실행 중인 컨테이너에 자동 적용되지 않으며, 운영 적용은 버스를 정지한 뒤 컨테이너 재생성·재연결이 필요하다. 커밋/푸시 및 패치 릴리즈는 별도 단계다.

## 자동 검증·이미지 빌드 결과

- 기존 실패 경계 4,422,677스텝 재현 성공; 수정 후 결정적 450만 스텝 통과.
- 실제 실린더·아날로그 FMU 각각 450만 스텝/36,000초(모델 시간 10시간) 통과. 시험 경과 약 266.285초.
- 매 스텝 어댑터 시간 일치, 시간 표본 93개에서 두 FMU 모두 native time 오차 0초. 기존 경계 전후 4,422,676/4,422,677/4,422,678스텝 포함.
- 단위 143개 실행: 142 통과, Windows PySOEM 전용 1개 제외.
- 실제 FMU IO 13개, F-KR 12개, Copley 8개 통과. 오류 주입 2종 및 독립 모델 계속 계산 확인.
- Docker 전체 빌드 성공. CTest, 단위/FMU 시험, 동적 PDO 매핑·저장/복원·IPC 장애 및 IO 회귀 통과.
- 이미지: ethercat-device-simulator:dev — sha256:e9865b75c8783e5cf94a751674bbf73a1229f2eb105c862ad0e8c9c3bac8429c
- 패키징된 runner/IO adapter 해시가 Linux 수정 소스와 일치함을 별도 확인.
- 운영 컨테이너 이미지: sha256:ce5dbe39aeb6f0289e222601b8afe1689b66f799238e7572999f792d0b3a3af2 — 자동 검증 당시 교체하지 않았으며 healthy 유지.
- 자동 검증 단계에는 물리 EtherCAT 10시간 시험·운영 배포·커밋/푸시·패치 릴리즈를 포함하지 않았다. 이후 운영 적용 근거는 다음 절을 따른다.

## 운영 적용·물리 EtherCAT 확인 (2026-12-01)

- 사용자가 기존 컨테이너를 중지한 후 공식 start.sh로 새 dev 이미지를 재생성·기동했다. 새 이미지 ID와 실행 컨테이너 ID 일치, health 정상.
- 기존 .env의 가상 3축 + CPX DI8/DO8 + Loader 2개 구성을 유지했다. 축 파라미터/state를 삭제하지 않았다. Motion Server 재연결은 기존 절차대로 PDO 매핑을 다시 적용·저장했다.
- Motion Server system/bus/reconnect 후 initialized=true, runtime_state=normal, 4 Slave OP, WKC=12/12, 진단 normal 확인.
- 재연결 명령 중 참조 클라이언트 heartbeat 제한으로 TCP가 한 차례 끊겼다. 서버의 동기 재연결은 완료됐으며 새 접속으로 정상 상태를 확인했다. Motion Server 소스 변경이나 서버 프로세스 재시작은 하지 않았다.
- Loader0/1에 반대 방향·동일 방향의 DO 4개 패턴을 2회씩 전송했다. 8건 모두 대응하는 DI 끝단 센서를 확인해 실제 EtherCAT → IO → 실린더 FMU → IO → EtherCAT 경로를 검증했다.
- 시험 종료 후 시작 시점 DO 값으로 복원하고 제어권 반납. 축 이동 명령 없음, 3축 속도 모두 0 및 Fault 없음.
- 연속 20개 bus 상태 표본에서 WKC=12/12/connected=true/wkc_ok=true 유지. Simulator ERROR/failed/Traceback 로그 0건.
- [운영 적용 결과](deployment-20261201.json). 모델 시간 10시간 가속 검증과 이번 짧은 물리 통신 확인은 별도 근거다.

## 축 Enable 검증 범위 정정 및 책임 구분 (2026-12-01)

운영 결과의 ‘정상’은 EtherCAT OP/WKC·Loader IO 응답·축 정지 및 Fault 없음 범위다. 저장된 최종 Statusword는 3축 모두 64(0x0040, Switch On Disabled)이며, **재연결 후 Servo On·Operation Enabled 도달 시험은 수행하지 않았다.** 축 속도 0/진단 normal은 Switched On 또는 Operation Enabled를 의미하지 않는다.

사용자는 Soft ESC의 현재 상태 전이를 유지하고 Motion Server의 준비 절차를 별도 수정하기로 결정했다. 최초 기동·재연결에서 필요한 0x0006 → 0x0007과 상태 확인을 서버가 수행하고, 마지막 Enable은 명시적 사용자 요청으로 처리하는 방향이다. [ADR-008](../../Design/ADR-008-diagnostic-fault.md)에 기록했다. 이번 문서 정리로 Soft ESC 코드·설정·실행 세션을 변경하거나 추가 축 시험을 수행하지 않았다. TD-002의 IO 시간 오차 수정·검증 완료 상태는 유지한다.
