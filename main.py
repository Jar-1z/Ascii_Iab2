import time

BITS = 32
FULL = 1 << BITS
HALF = FULL // 2
QUARTER = HALF // 2
THREE_QUARTERS = 3 * QUARTER


def intervals(frequencies):
    ranges = {}
    total = 0
    for symbol in sorted(frequencies):
        start = total
        total += frequencies[symbol]
        ranges[symbol] = (start, total)
    return ranges, total


def encode(data):
    frequencies = {}
    for symbol in data:
        frequencies[symbol] = frequencies.get(symbol, 0) + 1

    ranges, total = intervals(frequencies)
    if total >= QUARTER:
        raise ValueError('Файл слишком большой для 32-битного интервала')

    # Заголовок: количество разных байтов и пары (байт, частота).
    result = bytearray(len(frequencies).to_bytes(2, 'big'))
    for symbol in sorted(frequencies):
        result.append(symbol)
        result.extend(frequencies[symbol].to_bytes(4, 'big'))

    low, high = 0, FULL - 1
    pending = 0
    current_byte = 0
    bit_count = 0

    def write_bit(bit):
        nonlocal current_byte, bit_count
        current_byte = (current_byte << 1) | bit
        bit_count += 1
        if bit_count == 8:
            result.append(current_byte)
            current_byte = 0
            bit_count = 0

    for symbol in data:
        start, end = ranges[symbol]
        width = high - low + 1
        high = low + width * end // total - 1
        low = low + width * start // total

        while True:
            if high < HALF:
                bit = 0
            elif low >= HALF:
                bit = 1
                low -= HALF
                high -= HALF
            elif low >= QUARTER and high < THREE_QUARTERS:
                pending += 1
                low -= QUARTER
                high -= QUARTER
                low *= 2
                high = high * 2 + 1
                continue
            else:
                break

            write_bit(bit)
            for _ in range(pending):
                write_bit(1 - bit)
            pending = 0
            low *= 2
            high = high * 2 + 1

    if data:
        pending += 1
        bit = 0 if low < QUARTER else 1
        write_bit(bit)
        for _ in range(pending):
            write_bit(1 - bit)
        if bit_count:
            result.append(current_byte << (8 - bit_count))

    return result


def decode(data):
    if len(data) < 2:
        raise ValueError('Неверный формат файла')
    count = int.from_bytes(data[:2], 'big')
    if count > 256 or len(data) < 2 + count * 5:
        raise ValueError('Неверная таблица частот')

    frequencies = {}
    position = 2
    for _ in range(count):
        symbol = data[position]
        frequency = int.from_bytes(data[position + 1:position + 5], 'big')
        if symbol in frequencies or frequency == 0:
            raise ValueError('Неверная таблица частот')
        frequencies[symbol] = frequency
        position += 5

    ranges, total = intervals(frequencies)
    if total >= QUARTER:
        raise ValueError('Слишком большая сумма частот')
    if total == 0:
        return bytearray()
    if position == len(data):
        raise ValueError('Нет закодированных данных')

    bit_position = position * 8

    def read_bit():
        nonlocal bit_position
        if bit_position >= len(data) * 8:
            return 0
        bit = (data[bit_position // 8] >> (7 - bit_position % 8)) & 1
        bit_position += 1
        return bit

    low, high, value = 0, FULL - 1, 0
    for _ in range(BITS):
        value = value * 2 + read_bit()

    result = bytearray()
    for _ in range(total):
        width = high - low + 1
        scaled = ((value - low + 1) * total - 1) // width
        for symbol, (start, end) in ranges.items():
            if start <= scaled < end:
                break
        else:
            raise ValueError('Повреждённые данные')

        result.append(symbol)
        high = low + width * end // total - 1
        low = low + width * start // total

        while True:
            if high < HALF:
                pass
            elif low >= HALF:
                low -= HALF
                high -= HALF
                value -= HALF
            elif low >= QUARTER and high < THREE_QUARTERS:
                low -= QUARTER
                high -= QUARTER
                value -= QUARTER
            else:
                break
            low *= 2
            high = high * 2 + 1
            value = value * 2 + read_bit()

    return result


while True:
    mode = input("Enter mode (encode/decode): ").strip().lower()
    if mode not in ('encode', 'decode'):
        print('Неизвестный режим')
        
    source = input('Входной файл: ').strip()
    destination = input('Выходной файл: ').strip()
    if source == destination:
        print('Входной и выходной файлы должны различаться')
        

    started = time.perf_counter()
    try:
        with open(source, 'rb') as file:
            data = file.read()
        result = encode(data) if mode == '1' else decode(data)
        with open(destination, 'wb') as file:
            file.write(result)
    except (OSError, ValueError) as error:
        print('Ошибка:', error)
        

    elapsed = time.perf_counter() - started
    if mode == 'encode':
        print('Исходный размер:', len(data), 'байт')
        print('Сжатый размер:', len(result), 'байт')
        if data:
            print(f'Сжатый размер от исходного: {len(result) / len(data) * 100:.2f}%')
            print(f'Уменьшение размера: {(1 - len(result) / len(data)) * 100:.2f}%')
        else:
            print('Для пустого файла степень сжатия не определяется')
    print(f'Время: {elapsed:.6f} с')



