from functional_model.runtime.service import main
from functional_model.diagnostics.logging import log

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log.emit('SYSTEM', 'Lifecycle', str(exc), 'ERROR')
        log.exception('Model service failed')
        raise SystemExit(1) from None
