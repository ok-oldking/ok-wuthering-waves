"""Compile and run the PP-OCRv6 det/rec models (dynamic shapes, MaxPool same_upper) on CPU.

The OCR models come from the onnxocr-ppocrv6 package; install it with --no-deps.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import openvino as ov


def main():
    spec = importlib.util.find_spec("onnxocr")
    models = Path(spec.origin).parent / "models"
    core = ov.Core()
    print("openvino", ov.get_version())
    print("CPU", core.get_property("CPU", "FULL_DEVICE_NAME"), core.get_property("CPU", "OPTIMIZATION_CAPABILITIES"))
    failed = False
    for path, shape in ((models / "ppocrv6/small/det/det.onnx", (1, 3, 640, 640)),
                        (models / "ppocrv6/small/rec/rec.onnx", (1, 3, 48, 320))):
        model = core.read_model(path)
        model.reshape({model.inputs[0].any_name: [-1, 3, -1, -1]})
        try:
            compiled = core.compile_model(model, "CPU")
            compiled(np.random.rand(*shape).astype(np.float32))
            print(f"{path.parent.name}: OK")
        except Exception as error:
            failed = True
            print(f"{path.parent.name}: FAILED {error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
