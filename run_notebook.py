"""Выполняет ноутбук из корня репозитория и сохраняет в него результаты: python run_notebook.py hw6/hw6.ipynb"""
import sys
import time

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

path = sys.argv[1]
notebook = nbformat.read(path, as_version=4)
started = time.perf_counter()
try:
    NotebookClient(notebook, timeout=1200, kernel_name="python3", resources={"metadata": {"path": "."}}).execute()
except CellExecutionError as error:
    print(str(error)[-3000:])
    sys.exit(1)
finally:
    for cell in notebook.cells:
        if cell.cell_type == "code":  # в stderr пишет только JVM при старте
            cell.outputs = [o for o in cell.outputs if o.get("name") != "stderr"]
    nbformat.write(notebook, path)
    print(f"{path}: {time.perf_counter() - started:.0f} с")
