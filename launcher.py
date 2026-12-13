# Точка входа exe: если рядом с exe лежит свежий dota_companion.py — запускаем его,
# так обновления не требуют пересборки. Иначе — встроенную копию.
import os
import runpy
import sys

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    ext = os.path.join(here, "dota_companion.py")
    if os.path.exists(ext) and "--builtin" not in sys.argv:
        sys.path.insert(0, here)
        runpy.run_path(ext, run_name="__main__")
    else:
        import dota_companion
        dota_companion.main()
