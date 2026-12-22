import struct
import argparse
import sys

BITS_PER_PIXEL = {
    "bw": 1,
    "gray": 8,
    "rgb": 24,
}

def read_rows(path):
    rows = []
    with open(path, 'r', encoding="utf_8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(line.split())
    return rows


class PixelError(Exception):
    "ошибка в данных входного файла"

def parse_pixel(word, row_num, col_num, mode):
    """Переводит 24-битную двоичную строку в цвет (r, g, b)."""
    where = f"строка {row_num}, пиксель {col_num}"
    bits = BITS_PER_PIXEL[mode]

    if set(word) - {"0", "1"}:
        raise PixelError(f"{where}: допустимы только символы 0 и 1, получено '{word}'")
    if len(word) != bits:
        raise PixelError(f"{where}: в режиме {mode} нужно {bits} бит, получено  {len(word)}")

    if mode == "rgb":
        r = int(word[0:8], 2)
        g = int(word[8:16], 2)
        b = int(word[16:24], 2)
        return (r, g, b)

    if mode == "gray":
        v = int(word, 2)
        return (v, v, v)

    v = 255 if word == "1" else 0
    return(v, v, v)

def parse_image(rows, mode):
    """Превращает список строк со словами в таблицу цветов."""
    if not rows:
        raise PixelError("файл пуст: в нём нет ни одного пикселя")

    width = len(rows[0])
    for row_num, row in enumerate(rows, start=1):
        if len(row) != width:
            raise PixelError(
                f"строка {row_num}: {len(row)} пикселей, "
                f"а в первой строке {width}"
            )

    return [
        [parse_pixel(word, row_num, col_num, mode)
         for col_num, word in enumerate(row, start=1)]
        for row_num, row in enumerate(rows, start=1)
    ]

def scale_image(image, factor):
    if factor < 1:
        raise ValueError("коэицент масштаба должен быть не меньше 1")
    scaled = []
    for row in image:
        wide_row = []
        for pixel in row:
            wide_row.extend([pixel] * factor)
        for _ in range(factor):
            scaled.append(list(wide_row))
    return scaled

def write_bmp(path, image):
    """Записывает изображение (таблицу кортежей (r, g, b)) в 24-битный BMP."""
    height = len(image)
    width = len(image[0])

    # Каждая строка пикселей в BMP дополняется нулями до длины, кратной 4 байтам
    row_padding = (4 - (width * 3) % 4) % 4
    row_size = width * 3 + row_padding
    pixel_data_size = row_size * height

    header_size = 14 + 40
    file_size = header_size + pixel_data_size

    file_header = struct.pack(
        "<2sIHHI",
        b"BM",          # сигнатура формата
        file_size,      # размер всего файла
        0, 0,           # два зарезервированных поля
        header_size,    # с какого байта начинаются пиксели
    )
    info_header = struct.pack(
        "<IiiHHIIiiII",
        40,               # размер этого заголовка
        width,            # ширина в пикселях
        height,           # высота в пикселях
        1,                # число цветовых плоскостей (всегда 1)
        24,               # бит на пиксель
        0,                # сжатие: нет
        pixel_data_size,  # размер данных пикселей
        2835, 2835,       # разрешение (пикселей на метр, ~72 dpi)
        0, 0,             # палитра не используется
    )

    padding = b"\x00" * row_padding

    with open(path, "wb") as f:
        f.write(file_header)
        f.write(info_header)
        # BMP хранит строки снизу вверх
        for row in reversed(image):
            row_bytes = bytearray()
            for r, g, b in row:
                row_bytes.extend((b, g, r))   # порядок каналов: синий, зелёный, красный
            f.write(row_bytes)
            f.write(padding)


def positive_int(value):
    """Проверяет, что аргумент это целое число не меньше 1."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' не является целым числом")
    if number < 1:
        raise argparse.ArgumentTypeError("значение должно быть не меньше 1")
    return number


def build_parser():
    parser = argparse.ArgumentParser(
        description="Преобразует текстовый файл с двоичными числами в BMP-изображение."
    )
    parser.add_argument("input", help="путь к входному текстовому файлу")
    parser.add_argument("output", help="путь к выходному BMP-файлу")
    parser.add_argument(
        "--mode",
        choices=list(BITS_PER_PIXEL),
        default="rgb",
        help="формат пикселя: bw (1 бит), gray (8 бит), rgb (24 бита); по умолчанию rgb",
    )
    parser.add_argument(
        "--scale",
        type=positive_int,
        default=1,
        help="во сколько раз увеличить каждый пиксель; по умолчанию 1",
    )
    return parser


def main():
    args = build_parser().parse_args()

    try:
        rows = read_rows(args.input)
        image = parse_image(rows, args.mode)
        image = scale_image(image, args.scale)
        write_bmp(args.output, image)
    except PixelError as e:
        print(f"Ошибка в данных: {e}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("Ошибка: входной файл не является текстовым файлом в кодировке UTF-8",
              file=sys.stderr)
        return 1
    except OSError as e:
        print(f"Ошибка работы с файлом: {e}", file=sys.stderr)
        return 1

    print(f"Готово: {args.output} ({len(image[0])}x{len(image)} пикселей)")
    return 0


if __name__ == "__main__":
    sys.exit(main())