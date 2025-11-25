import configparser
import logging
import os
import subprocess

logging.basicConfig(
    level=logging.INFO,  # Установите logging.DEBUG для более подробного вывода
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_settings_with_configparser(filename: str | None = "settings.ini") -> dict[str, str]:
    # Пример структуры файла settings.ini:
    # [DEFAULT]
    # PHONE_IP_ADDRESS = 192.168.1.100
    # ADB_PORT = 5555
    # DESTINATION_BASE_FOLDER_ON_PC = /backup

    config = configparser.ConfigParser()

    default_settings = {
        "PHONE_IP_ADDRESS": "192.168.1.100",
        "ADB_PORT": "5555",
        "DESTINATION_BASE_FOLDER_ON_PC": "/backup",
    }

    filename = filename or "settings.ini"

    if not os.path.exists(filename):
        logger.info(f"⚙️ Файл конфигурации '{filename}' не найден. Создаю новый с настройками по умолчанию.")
        config["DEFAULT"] = default_settings
        try:
            with open(filename, "w") as f:
                config.write(f)
        except OSError as e:
            logger.error(f"⚠️ Ошибка при создании файла конфигурации {filename}: {e}")

    try:
        config.read(filename)
    except Exception as e:
        logger.error(f"⚠️ Ошибка при чтении файла конфигурации {filename}: {e}")

    return {key: config.get("DEFAULT", key, fallback=default_value) for key, default_value in default_settings.items()}


# Папки на Android-телефоне, из которых нужно сделать резервную копию
# Убедитесь, что пути правильные для вашего телефона.

SOURCE_FOLDERS_ON_PHONE = [
    "/sdcard/Alarms",
    "/sdcard/Audiobooks",
    "/sdcard/DCIM",
    "/sdcard/Documents",
    "/sdcard/Download",
    "/sdcard/EditedOnlinePhotos",
    "/sdcard/Images",
    "/sdcard/Notifications",
    "/sdcard/Pictures",
    "/sdcard/PhotoIdeas",
    "/sdcard/Ringtones",
    "/sdcard/VK",
    "/sdcard/WhatsApp",
    "/sdcard/bluetooth",
    "/sdcard/img2insta",
]


def format_bytes(bytes_value: int | str | None) -> str:
    if bytes_value is None:
        return "размер неизвестен"

    try:
        # Пытаемся преобразовать значение в целое число
        bytes_value = int(bytes_value)
    except (ValueError, TypeError):
        return "размер неизвестен"

    if bytes_value < 0:
        return "Недопустимое значение (байты не могут быть отрицательными)"

    if bytes_value < 1024:
        return f"{bytes_value} B"
    elif bytes_value < 1024 * 1024:
        kb_value = bytes_value / 1024
        return f"{kb_value:.2f} KB"
    elif bytes_value < 1024 * 1024 * 1024:
        mb_value = bytes_value / (1024 * 1024)
        return f"{mb_value:.2f} MB"
    else:
        gb_value = bytes_value / (1024 * 1024 * 1024)
        return f"{gb_value:.2f} GB"


def run_adb_command(command: list[str], suppress_output: bool = False) -> str | None:
    """Выполняет команду adb и возвращает вывод."""
    try:
        # Для adb shell команд, часто требуется text=True для корректного декодирования
        result = subprocess.run(  # noqa: S603
            command,
            capture_output=True,
            text=True,
            check=True,  # Проверяет код возврата, вызывает исключение при ошибке
            encoding="utf-8",  # Указываем кодировку для корректного отображения вывода
        )
        if not suppress_output and result.stdout:
            logger.debug(f"ADB stdout: {result.stdout.strip()}")
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        logger.error(f"Ошибка выполнения команды adb: {' '.join(command)}, {e}")
        logger.error(f"Вывод stdout: {e.stdout.strip()}")
        logger.error(f"Вывод stderr: {e.stderr.strip()}")
        return None
    except FileNotFoundError:
        logger.error("Ошибка: Команда 'adb' не найдена. Убедитесь, что adb установлен и находится в PATH.")
        return None


def connect_adb_wifi(ip_address: str, port: str | int) -> bool:
    logger.info(f"🔗 Попытка подключения к ADB по Wi-Fi: {ip_address}:{port}...")
    # Сначала переводим adb в режим TCP/IP (это нужно было сделать по USB один раз)
    # run_adb_command(["adb", "tcpip", port]) # Это выполнять только при подключении по USB

    connection_command = ["adb", "connect", f"{ip_address}:{port}"]
    # Подавляем stdout для connect, чтобы не загромождать логи, если connect успешен
    output = run_adb_command(connection_command, suppress_output=True)

    if output and f"connected to {ip_address}:{port}" in output:
        logger.info(f"✅ Успешно подключено к {ip_address}:{port}")
        return True
    elif output and f"already connected to {ip_address}:{port}" in output:
        logger.info(f"✅ Уже подключено к {ip_address}:{port}")
        return True
    else:
        logger.warning(
            f"❗ Не удалось подключиться к {ip_address}:{port}. "
            "Убедитесь, что телефон и ПК в одной Wi-Fi сети, "
            "adb tcpip был выполнен по USB (один раз) и отладка по Wi-Fi включена."
        )
        return False


def disconnect_adb_wifi(ip_address: str, port: str | int) -> None:
    logger.info(f"⛓️‍💥 Отключение от ADB по Wi-Fi: {ip_address}:{port}...")
    run_adb_command(["adb", "disconnect", f"{ip_address}:{port}"])
    logger.info("✅ Отключено.")


def escape_path_for_adb_shell(file_path: str) -> str:
    # Заменяем все специальные символы, которые могут быть интерпретированы шеллом
    # на их экранированные версии с помощью обратного слеша.

    chars_to_escape_directly = {" ", "&", "#", "$", "(", ")", "|", ";", "<", ">", "*", "?", "'", '"'}

    escaped_path_parts = []
    for char in file_path:
        if char == "\\":
            escaped_path_parts.append("\\\\")  # Экранируем сам обратный слеш как '\\'
        elif char in chars_to_escape_directly:
            escaped_path_parts.append("\\" + char)  # Экранируем другие специальные символы как '\символ'
        else:
            escaped_path_parts.append(char)

    return "".join(escaped_path_parts)

    # escaped_internal_quotes = path.replace("'", "'\\''")
    # return f"'{escaped_internal_quotes}'"


def check_devices(ip_address: str, port: str | int, disconnect_on_error: bool = False) -> bool:
    # Проверяем, что устройство действительно отображается как подключенное после попытки соединения
    # Ищем конкретную строку 'ip:port device'

    devices_output = run_adb_command(["adb", "devices"])
    if devices_output is None or f"{ip_address}:{port}\tdevice" not in devices_output:
        logger.critical(
            f"❗ Ошибка: Хотя подключение к {ip_address}:{port} было инициировано, "
            "устройство не отображается в 'adb devices' как 'device'. "
            "Убедитесь, что отладка по Wi-Fi включена и авторизована на телефоне, "
            "а также что нет других подключенных устройств, мешающих этому соединению."
        )
        if disconnect_on_error:
            disconnect_adb_wifi(ip_address, port)  # Чистим соединение перед выходом
        return False
    return True


def skip_if_sizes_equal(size_on_pc: int, size_on_phone: int | None, dst_file_path: str) -> bool:
    if size_on_phone is not None and size_on_phone == size_on_pc:
        logger.debug(f"⏩ {dst_file_path} существует на ПК и имеет такой же размер ({size_on_phone})")
        return True
    else:
        if size_on_phone is None:
            logger.info(f"⚠️ {dst_file_path} существует на ПК, но не удалось получить размер на телефоне")
        else:
            logger.info(
                f"⚠️ {dst_file_path} существует на ПК, но размер на телефоне отличается ({size_on_pc} {size_on_phone})"
            )
        return False


def get_size_on_phone(ip_address: str, port: str | int, file_on_phone_full_path: str) -> int | None:
    try:
        # Получаем размер файла на телефоне
        # adb shell stat -c %s "путь/к/файлу"
        size_on_phone_command = [
            "adb",
            "-s",
            f"{ip_address}:{port}",
            "shell",
            "stat",
            "-c",
            "%s",
            escape_path_for_adb_shell(file_on_phone_full_path),
        ]
        size_on_phone_output = run_adb_command(size_on_phone_command)
        if size_on_phone_output:
            return int(size_on_phone_output.strip())
    except (ValueError, TypeError):
        logger.warning(f"⚠️ Не удалось получить размер файла на телефоне для {file_on_phone_full_path}")

    return None


def pull_from_phone(
    ip_address: str, port: str | int, file_on_phone_full_path: str, destination_file_path: str
) -> str | None:
    return run_adb_command(
        [
            "adb",
            "-s",
            f"{ip_address}:{port}",
            "pull",
            "-a",
            file_on_phone_full_path,
            destination_file_path,
        ]
    )


def check_is_folder_available(ip_address: str, port: str | int, source_folder: str) -> bool:
    check_folder_command = [
        "adb",
        "-s",
        f"{ip_address}:{port}",
        "shell",
        f"test -d '{escape_path_for_adb_shell(source_folder)}' && echo 'exists'",
    ]

    folder_exists_output = run_adb_command(check_folder_command, suppress_output=True)
    if not folder_exists_output or "exists" not in folder_exists_output:
        logger.warning(f"⚠️ Папка '{source_folder}' не существует или недоступна на телефоне. Пропускаю.")
        return False

    return True


def main() -> None:
    logger.info("🚀 Запуск скрипта резервного копирования")

    settings = load_settings_with_configparser("settings.ini")
    if not settings:
        logger.critical("🚨 Не удалось загрузить настройки. Завершение работы.")
        return

    ip_address = settings["PHONE_IP_ADDRESS"]
    port = settings["ADB_PORT"]
    destination_base_folder = settings["DESTINATION_BASE_FOLDER_ON_PC"]

    # Пытаемся установить Wi-Fi соединение
    if not connect_adb_wifi(ip_address, port):
        logger.critical("🚨 Не удалось установить ADB Wi-Fi соединение. Проверьте настройки и подключение.")
        return

    if not check_devices(ip_address, port):
        return

    logger.info(f"✅ Устройство {ip_address}:{port} успешно подключено и авторизовано.")

    os.makedirs(destination_base_folder, exist_ok=True)
    logger.info(f"📂 Резервные копии будут сохранены в: {destination_base_folder}")

    for source_folder in SOURCE_FOLDERS_ON_PHONE:
        logger.info(f"🔍 Сканирование папки на телефоне {source_folder}...")

        if not check_is_folder_available(ip_address, port, source_folder):
            logger.warning(f"⚠️ Папка '{source_folder}' не существует или недоступна на телефоне. Пропускаю.")
            continue

        # Получаем список файлов (полные пути) с помощью find -type f
        files_str = run_adb_command(
            [
                "adb",
                "-s",
                f"{settings['PHONE_IP_ADDRESS']}:{settings['ADB_PORT']}",
                "shell",
                "find",
                source_folder,
                "-type",
                "f",
            ]
        )
        if not files_str:
            logger.warning(f"⚠️ Не удалось получить список файлов в папке {source_folder} на телефоне.")
            continue

        files_to_copy = ["/" + x.removeprefix("/") for x in files_str.splitlines()]
        # Обработка пустых папок
        if not files_to_copy:
            logger.info(f"Папка '{source_folder}' пуста. Пропускаю.")
            continue

        logger.info(f"📦 Найдено {len(files_to_copy)} файлов в '{source_folder}'. Начинаю копирование...")

        for i, file_on_phone_full_path in enumerate(files_to_copy):
            clean_file_on_phone_full_path = os.path.normpath(file_on_phone_full_path)
            # clean_source_folder = os.path.normpath(source_folder)

            relative_file = clean_file_on_phone_full_path.removeprefix("/sdcard/")
            destination_file_path = os.path.join(destination_base_folder, relative_file)

            size_on_phone = None

            if os.path.exists(destination_file_path):
                size_on_phone = get_size_on_phone(ip_address, port, file_on_phone_full_path)
                size_on_pc = os.path.getsize(destination_file_path)

                if skip_if_sizes_equal(size_on_pc, size_on_phone, destination_file_path):
                    continue

            os.makedirs(
                os.path.dirname(destination_file_path),
                exist_ok=True,
            )

            logger.info(
                f"📤 Копирование [{i + 1}/{len(files_to_copy)}] {format_bytes(size_on_phone)} {clean_file_on_phone_full_path}"
            )
            pull_from_phone(ip_address, port, clean_file_on_phone_full_path, destination_file_path)

    logger.info("✅ Процесс резервного копирования завершен.")
    disconnect_adb_wifi(ip_address, port)


# Точка входа: запуск скрипта резервного копирования Android
if __name__ == "__main__":
    main()
