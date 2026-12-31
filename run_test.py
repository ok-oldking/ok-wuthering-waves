"""Run one unittest module without racing OCR warmup against Python shutdown."""

import faulthandler
import os
import sys
import unittest
from unittest.mock import patch


def translate_for_test(task, message):
    # Isolated fixtures and TaskTestCase construct tasks without an app.
    app = getattr(task, '_app', None)
    return app.tr(message) if app is not None else message


def main():
    # Windows CI hosts can advertise AMX instructions that the VM cannot execute.
    # Cap oneDNN below AMX before OpenVINO loads. Do not cap at AVX2: OpenVINO
    # 2026.5 then fails to compile the OCR MaxPool on AVX-512 hosts.
    os.environ.setdefault('ONEDNN_MAX_CPU_ISA', 'AVX512_CORE_VNNI')
    faulthandler.enable()
    faulthandler.dump_traceback_later(120, repeat=True)
    # TaskExecutor.ocr_lib still loads real models synchronously when a test
    # needs OCR. Template-only tests never start the native model loader.
    with patch('ok.task.TaskExecutor.TaskExecutor.init_default_ocr', lambda self: None), \
            patch('ok.task.task.BaseTask.tr', translate_for_test):
        program = unittest.main(module=None, verbosity=2, exit=False)
    result = program.result
    if not result.wasSuccessful():
        for test, tb in result.failures + result.errors:
            last = tb.strip().splitlines()[-1] if tb.strip() else ''
            print(f'::error title=Test failed::{os.path.basename(sys.argv[1])} | {test} | {last}')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
