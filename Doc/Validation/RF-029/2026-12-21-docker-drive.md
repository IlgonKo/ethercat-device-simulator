# RF-029 — 4단계 Docker 드라이브 통합 시험

- 2026-12-21 · Edge-ubuntu · DTC `1faa63c` 이후 시험 코드 · Motion Server `6d68ef6` (TD-061)
- [RF-029](../../RF/RF-029-cia402-drive-common-adapter.md) · [3단계 검증](2026-12-21-drive-adapter.md) · [v2 FMU 검증](2026-12-21-td-009-fault-reset.md)
- **판정** — 일반 운전과 PP·PV 복귀 후 즉시 재Homing은 통과했다. 이전 모드를 강제로 Homing으로 둔 상태에서 직전 B4 해제가 모델에 반영되기 전에 다시 요청하면 한 건의 조기 완료가 재현된다. 공개 API 및 물리 EtherCAT 연동은 5단계 범위다.

## 시험 경로

[시험 스크립트](../../../scripts/docker/dtc/test-drive.sh)가 DTC와 Emulator를 일회성 이미지로 빌드한다. 두 컨테이너는 격리된 루프백에서 UDP로 통신한다. [시험 Master](../../../tests/rf029/drive.py)가 Unix 소켓으로 EtherCAT 프레임을 보내고 C++ Slave가 이를 처리한다. Slave와 Device Profile Runtime은 실제 일괄 IPC를 사용한다. NIC와 운영 컨테이너, 운영 파라미터는 사용하지 않는다.

- 가상축 4개를 OP로 전환한다. [Emulator 시험부](../../../tests/rf029/host.py)가 정식 F-KR v2 직선축 `x`, 회전축 `r`, Copley `c` 및 시험축 `probe`를 실행한다.
- [시험축](../../../tests/rf029/probe.py)은 v2 직선 FMU에 포함된 소스 사본에서만 Homing 대기 시간을 제거하고 B14로 Fault를 주입한다. 정식 FMU에는 이 입력이 없다. 시험 후 임시 파일을 삭제한다.
- RF-031 도입 전까지 시험 Master 쪽 시계가 단조 증가 시간 기준 1배속 누적 목표 Step을 계산한다. 모델 Step과 IPC 주기는 각각 2 ms이고 Master는 교환 사이에 약 4 ms를 기다린다. 지연 수치는 관측값이며 주기 성능 보증값이 아니다.
- [TD-061 연결 코드](../../../tests/rf029/td061.py)는 지정한 Motion Server의 `start_homing`, `update_homing_state`와 CMMT-AS 프로파일을 직접 호출한다. 세션, 정지 확인 및 PDO 주기 경계는 시험용으로 제공한다. Motion Server 프로세스, API 클라이언트와 PySOEM은 실행하지 않는다.

## 정상 시험 결과

| 항목 | 결과 |
| --- | --- |
| DTC 자체 회귀 | 19건 통과 |
| 단독 시험 Master | 1,200회 주기 교환 통과 |
| TD-061 연결 | 1,233회 주기 교환 통과. 매 교환에서 LWR과 LRD 각각 WKC 4/4. 통신 Fault와 잘못된 UDP 입력 없음 |
| 직선·회전 운전 | 양·음의 PP 목표 수락과 도달, PV와 Halt 후 비재개, Jog 저속·고속·역전·해제, Disable 및 Quick Stop 후 명시적 재활성화 통과 |
| Homing | 정식 두 축에서 미시작, 진행, Halt 중단, 정상 완료 및 PP의 B12 수락 확인. 안정 상태에서 PDO와 SDO `0x6041` 일치 |
| 모의 피드백 | 7개 B13·B12·B10 조합에 B15 두 값을 적용한 14건 통과. B13 오류 우선, 목표 미도달 대기, PP의 B12로 Homing 완료 불가 확인 |
| 한 Step 완료 | 시험축 최초 및 재Homing 통과. B4 High 유지 중 재시작 없이 B4 해제 후 PP로 복귀 |
| Copley | PP 통과. 미지원 Jog로 해당 축만 Fault, PP 복귀 후에도 Fault 유지, B7 Reset 및 명시적 Enable 통과 |

### 지연과 중간 상태 누락

직선축은 PP, 회전축은 PV에서 시작했다. 첫 완료 직후 B4 해제 처리를 180 ms 늦췄다. 완료 피드백부터 이전 모드 복원 확인까지 각각 196.1 ms, 198.2 ms가 걸렸다. 복귀 직후 추가 운전이나 대기 없이 재Homing해도 두 축 모두 새 요청을 완료했다.

재Homing에서는 B4 Start 처리를 120 ms 늦추고 이전에 수신한 완료 패킷을 기존 순번 그대로 재전송했다. 이후 50 Step 중 1~49번째 진행 출력은 보류하고 마지막 출력만 게시했다. Master가 B15 OFF와 진행 중 상태를 보지 못해도 새 원점 반영 후 정상 복귀했다. 직선축 원시 위치 `2000 → 0`, 회전축 `-3000000 → 0`을 확인했다. 이미 준비된 모드 6에서도 직선축 `-1000 → 0`, 회전축 `2000000 → 0` 및 좌표 변화 없는 연속 요청이 통과했다. 위치는 시험의 검증값으로만 사용했다.

### Fault Reset

시험축에 한 프레임 안에서 B7 High·Low를 차례로 쓰면 두 데이터그램의 WKC는 각각 1이다. IPC에는 최종 Low만 전달됐고 220 ms 동안 Fault가 유지됐다. 수동 재시도 후 High 구간에 Fault를 재발시켰다. High 유지로 자동 해제되지 않았고 다음 상승에서만 해제됐다. DTC가 송신에 사용한 시각 기준 High·Low·High는 각각 101.950 ms, 168.096 ms, 101.915 ms였다. Master가 쓴 `0x6040`은 유지됐다. Reset 후 `0x000F`만으로 활성화되지 않았고 `0x0006 → 0x0007 → 0x000F` 순서로 재활성화됐다.

## 미해결 경계 사례 — 같은 모드에서 직전 완료값이 남은 경우

별도 시험에서 처음부터 서버 내부의 이전 운전 모드를 `homing`으로 지정했다. Motion Server `6d68ef6`의 `set_mode`가 허용하는 CMMT-AS 모드는 PP·PV·Jog·CSP다. 이 조건이 공개 API로 발생한다고 판단할 근거는 아직 없다.

1. 직선축의 첫 Homing 완료 후 B4 Low 처리를 180 ms 지연했다. TD-061은 원래 모드도 6이므로 Mode Display가 그대로인 상태에서 첫 복원을 종료했다.
2. 바로 재요청하자 목표 Step이 308까지 증가하고 UDP 순번이 78에서 89로 증가했다. 실제 완료 Step은 257에 머물렀다. 새 패킷에 직전의 `0x9427`이 계속 실렸다. 통신 Fault는 없었다.
3. 두 번째 Start를 송신했지만 FMU가 새 Step을 계산하기 전에 TD-061은 재요청 후 91.9 ms에 `complete`를 반환했다. 오래된 순번의 패킷을 걸러내는 것만으로는 이 경우를 구분할 수 없다.
4. 비교 시험에서 B4를 해제하고 Mode Display 6, Operation Enabled, `SW & 0x3400 == 0x0400`을 확인했다. 이때 SW는 `0x8427`이었다. 이후 새 B4 상승을 보낸 요청은 174.4 ms 후 새 완료 출력을 받았다.

**제안** — 같은 모드에서 연속 요청을 지원하려면 요청 측에서 B4 Low 이후 준비 상태를 확인한 뒤 다음 Start를 허용하는 방법을 검토한다. F-KR v2로 확인한 조건이며 다른 드라이브에는 별도 검토가 필요하다. B15 전이 추적이나 DTC의 Statusword 보정은 추가하지 않았다. 두 프로젝트의 제품 코드는 그대로다.

## 재현 방법

Linux x86-64에서 [DTC 빌드 입력](../../../dtc/README.md)과 [Emulator 모델 파일](../../../emulator/README.md)을 준비한다. 저장소 루트에서 다음을 실행한다. 두 번째 시험부터는 TD-061이 반영된 Motion Server 경로가 필요하다. 지정한 경로의 Python 패키지 다섯 개만 읽기 전용으로 연결한다.

```bash
bash scripts/docker/dtc/test-drive.sh
export RF029_MOTION_SERVER_ROOT=/path/to/motion-server
bash scripts/docker/dtc/test-drive.sh
bash scripts/docker/dtc/test-drive.sh --stall-release
```

마지막 명령은 경계 사례만 재현한다. 현재의 조기 완료를 발견하면 비교 시험 뒤 `TD-061 reported completion before the FMU processed the next Start`로 실패한다. 두 정상 시험과 결과를 구분한다.
