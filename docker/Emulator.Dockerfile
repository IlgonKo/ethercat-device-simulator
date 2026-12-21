# Same pinned CPython and offline wheels as the simulator. No native bus stack.
FROM python@sha256:d764629ce0ddd8c71fd371e9901efb324a95789d2315a47db7e4d27e78f1b0e9 AS base
FROM base AS dependencies
COPY docker/requirements-fmi.txt /tmp/requirements-fmi.txt
COPY docker/wheels/ /tmp/wheels/
RUN python -m venv /opt/fmi && /opt/fmi/bin/pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-fmi.txt

FROM base
ENV PATH=/opt/fmi/bin:$PATH PYTHONPATH=/opt/emulator/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
WORKDIR /opt/emulator
COPY --from=dependencies /opt/fmi /opt/fmi
COPY src/fmu_runtime_emulator/ src/fmu_runtime_emulator/
COPY src/functional_model/runtime/fmi/ src/functional_model/runtime/fmi/
COPY src/functional_model/remote_io/adapter/fmi.py src/functional_model/remote_io/adapter/
COPY src/functional_model/cia402_drive/model_definitions/copley_drive_sim/ src/functional_model/cia402_drive/model_definitions/copley_drive_sim/
USER 65534:65534
RUN python -c "import fmpy.fmi3, fmu_runtime_emulator.host"
ENTRYPOINT ["python", "-m", "fmu_runtime_emulator"]
