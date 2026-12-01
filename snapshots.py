from datetime import datetime
from pathlib import Path
import re

import cv2

MA2_BOXES = ('box01_train', 'box02_train', 'box03_train', 'box04_valid', 'box05_test')
MA2_LABELS = ('01_carrot_only', '02_green_bean_only', '03_mix_normal',
              '04_mix_wrong_proportion', '05_hard_cases', '06_empty_tray')
MA2_CLASSES = tuple(f'MA2/{box}/{label}' for box in MA2_BOXES for label in MA2_LABELS)
MI3_LABELS = ('01_carrot_only', '02_peas_only', '03_unknown_white_only',
              '04_mix_normal', '05_mix_wrong_proportion', '06_hard_cases', '07_empty_tray')
MI3_CLASSES = tuple(f'MI3/{box}/{label}' for box in MA2_BOXES for label in MI3_LABELS)
MB1_LABELS = ('01_barley_only', '02_carrot_only', *MA2_LABELS[2:])
MB1_CLASSES = tuple(f'MB1/{box}/{label}' for box in MA2_BOXES for label in MB1_LABELS)
MK2_LABELS = ('01_yardlong_bean_only', '02_rice_only', '03_purple_sweet_potato_only',
              *MI3_LABELS[3:])
MK2_CLASSES = tuple(f'MK2/{box}/{label}' for box in MA2_BOXES for label in MK2_LABELS)
DATASET_CLASSES = (*MK2_CLASSES, *MB1_CLASSES, *MA2_CLASSES, *MI3_CLASSES)


def snapshot_folder(root, category):
    category = category.strip()
    root = Path(root).resolve()
    if category in DATASET_CLASSES:
        folder = root / category
        if folder.resolve() != folder:
            raise ValueError('Dataset folder must stay at its assigned path.')
        return folder
    reserved = re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])',
                            category.split('.')[0], re.IGNORECASE)
    if (not category or len(category) > 80 or category.endswith('.') or reserved
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', category)):
        raise ValueError('Enter a valid category (1-80 characters; no path separators).')
    folder = (root / category).resolve()
    if folder.parent != root:
        raise ValueError('Category must stay inside snapshots.')
    return folder


def dataset_image_count(folder):
    return sum(image.is_file() and not image.stem.lower().endswith(('_before', '_after'))
               for image in folder.glob('*.png'))


def save_snapshot(frame, root, category, tag=''):
    if tag not in ('', 'before', 'after'):
        raise ValueError('Invalid snapshot tag.')
    folder = snapshot_folder(root, category)
    ok, encoded = cv2.imencode('.png', frame)
    if not ok:
        raise RuntimeError('Could not encode image.')
    folder.mkdir(parents=True, exist_ok=True)
    label = category.strip().rsplit('/', 1)[-1]
    target = folder / f'{label}_{datetime.now():%Y%m%d_%H%M%S_%f}{"_" + tag if tag else ""}.png'
    # Python file IO supports Thai paths on Windows; exclusive creation prevents overwrites.
    with target.open('xb') as output:
        output.write(encoded.tobytes())
    return target
