# RF-029 — 3단계 외부 드라이브 어댑터 연동 검증

- 2026-12-21 · Edge-ubuntu · 기준 커밋 `c005961` 이후 작업본
- [RF-029](../../RF/RF-029-cia402-drive-common-adapter.md) · [ADR-013](../../Design/ADR-013-drive-model-interface.md) · [TD-009 및 v2 해시](2026-12-21-td-009-fault-reset.md)
- Linux에서 기존 F-KR v2 직선·회전 FMU와 Copley Drive Sim을 사용했다. 실제 EtherCAT NIC, 운영 파라미터 및 운영 컨테이너에는 접근할 필요가 없는 시험이다.

## 시험 결과

| 경로 | 결과 |
| --- | --- |
| DTC 단위·패킷·오프라인 Slave 회귀 | 19개 통과 |
| M3 통신·Emulator·실제 FMU·UDP 회귀 | 55개 통과 |
| DTC와 실제 FMU 간 양방향 변환 | 2개 통과 |
| 로컬 F-KR·Jog·설정 회귀 | 31개 통과. 직선 3,299회와 회전 3,146회의 기존 기준 대비 위치·속도 인코딩 최대 오차 0 |
| 분리한 Docker 이미지 검사 | DTC 빌드 내 19개, Emulator 이미지 내 55개 통과. 위와 같은 시험을 반복하여 합계에서 제외 |

[프리셋 검증](../../../tests/m3/test_emulator_config.py)과 [Wrapper 검증](../../../tests/m3/test_emulator_models.py)에서 v2 파일 누락, v1 파일명, 축 종류 뒤바뀜, 기존 입력명, 잘못된 자료형·단위를 거부했다. 별도 확인에서 실제 v1 두 파일을 v2 Wrapper에 직접 넘겨도 축 이름과 함께 `quick_stop_mode` 불일치를 표시했다. 각 프리셋과 FMU의 일치 여부를 검사한다. DTC와 Emulator 사이의 이름·인터페이스 확인만으로 직선·회전 설정의 일치 여부까지 알 수는 없다.

## OD와 공통 신호

[공통 어댑터 시험](../../../tests/dtc/test_dtc_drive.py)에서 서로 다른 값으로 입력 17개와 출력 4개의 순서, 정수 부호, UInt16 제어·상태 비트와 물리량 변환을 검사했다. 원시 위치와 속도는 `0x2194`의 단위 지수를 사용한다. 회전축은 deg와 rad 사이를 변환하며 `0x6068`은 두 축 모두 ms에서 s로 변환한다. 음의 속도 한계는 크기로 전달하고 Jog REAL 값에는 정수 속도 지수를 적용하지 않는다.

- 동일 시퀀스의 이전 PDO가 SDO로 갱신한 `0x6081`을 덮지 않았다. 이후 새 PDO는 반영됐다. 파라미터 저장·복원 회귀도 통과했다.
- SW B13·B12·B10의 여섯 조합과 B15 즉시 변경을 주입했다. 같은 축에서 PDO와 SDO의 원시 피드백이 일치했다. 상위 서버의 복원 판정은 별도 시험이다.
- [실제 FMU 왕복 시험](../../../tests/integration/test_m3_drive_contract.py)은 시험용 송수신 큐에 양쪽 패킷을 넣어 OD와 Wrapper를 연결했다. 직선·회전축의 Homing 완료 SW는 모두 `0x9427`이다. B4를 해제하고 PP로 전환했다. 직선축은 +1 mm(원시 1,000), 회전축은 −2°(원시 −2,000,000)에 도달했고 최종 속도는 모두 0이었다.

## B7 및 Copley

- 단조 시계를 주입해 유지 시간 경계, 관측 누락과 수동 재시도, 중첩 요청, 장시간 High, IPC 간격 증가, 비활성화, 통신 장애와 재연결을 대조했다. 각 축의 원본 `0x6040`과 다른 제어 비트는 유지됐다.
- 실제 단조 시계로 한 번 더 측정한 결과 ON에서 첫 OFF 이미지까지 100.626 ms, 이후 수동 재요청까지 101.167 ms였다. 이는 DTC가 출력 이미지를 만든 시각 기준이다. FMU 관측 지연이나 실시간 상한을 측정한 값은 아니다.
- Copley에서 Jog 요청으로 Fault를 발생시켰다. PP 모드 복귀만으로 해제되지 않았다. B7이 한 스냅샷만 High였을 때 2 ms 간격으로 모델 입력이 50회 High, 50회 Low였다. `0x0040` 상태 마스크를 확인하고 Shutdown, Switch On, Enable 순서로 복귀했다. 같은 패킷의 F-KR 회전축은 계속 Operation Enabled였다. 기능별 차이는 [호환성 표](../../RF/RF-029-cia402-drive-common-adapter.md#3단계-호환성-판정)에 기록했다.

## 로컬 UDP 확인

[시험 클라이언트](../../../scripts/validation/run-emulator-udp.py)와 실제 Emulator를 Linux 루프백에서 실행했다. 구성마다 1,000 Step 벤치마크 후 모델을 초기화하고 명시적으로 시작했다. 각 4초 동안 8 ms 간격으로 2 ms Step 4개씩 요청했다.

| 구성 | 주기 | 운전 Step | 축당 PP 완료 | Fault | 잘못된 패킷 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 직선 3축, 실린더 2개 | 500 | 2,000 | 27 | 0 | 0 |
| 직선·회전·Copley, 실린더, 아날로그 지연 | 500 | 2,000 | 26 | 0 | 0 |

## 재현 범위

FMPy와 Linux용 FMU 5개, RF-028의 오프라인 Slave 실행 파일이 있는 환경에서 저장소 루트 기준으로 실행한다. DTC 시험의 기본 경로는 `build/rf028/native/cmmt_simulator`이며 `DTC_TEST_BINARY`로 변경할 수 있다.

```bash
export PYTHONPATH=src:.
python -m unittest discover -s tests/dtc -t . -v
python -m unittest discover -s tests/m3 -t . -v
python -m unittest tests.integration.test_m3_drive_contract -v
python -m unittest tests.integration.test_f_kr_fmu tests.integration.test_jog_speed tests.unit.test_fmu_configuration -v
```

각 이미지의 단독 시험과 호스트 내 연동을 확인했다. 4단계의 두 컨테이너 간 운전·Start 지연·모드 복원 시나리오, 5단계의 Windows Motion Server와 물리 버스 시험은 남아 있다.
