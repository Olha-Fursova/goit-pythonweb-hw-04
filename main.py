import asyncio
import argparse
import shutil
from pathlib import Path
import logging
from uuid import uuid4

# Додала логування
logging.basicConfig(level=logging.ERROR, format="%(asctime)s - %(levelname)s - %(message)s")

# Створила обмеження на обробку файлів одночасно, щоб не перевантажити систему
# Не впевнена чи це необхідно для задачі, але думала, що це допоможе уникнути 
# завантаженню одночасно завеликої кількості файлів
copy_semaphore = asyncio.Semaphore(20)

# Для простішого масштабування та структурування коду виділила парсинг в окрему функцію
def parse_args():
    parser = argparse.ArgumentParser(description="Sort files by extension")
    parser.add_argument("source", help="Source folder")
    parser.add_argument("output", help="Output folder")
    return parser.parse_args()

# Бузпосередня рекурсивна функція read_folder, яка перевіряє кожен елемент у наданому вихідному шляху(папці)
# та розподіляє на два типи: папка або файл. Якщо натрапляє при ітерації на папку, то додає її
# до завдань та викликає функцію рекурсивно для подальшого відкриття папки та пошуку файлів. Якщо 
# натрапляє на файл, то додає його до завдань та викликає функцію копіювання. Перед завершенням
# очікує на виконання всіх кроків до кінця, за рахунок асинхронізації та залучення методу gather.
async def read_folder(source: Path, output: Path, semaphore: asyncio.Semaphore):
    tasks = []
  
    try:
        for item in source.iterdir():
            if item.is_dir():
                tasks.append(read_folder(item, output, semaphore))
            else:
                tasks.append(copy_file(item, output, semaphore))
    
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    except Exception as e:
        logging.error(f"Cannot access {source}: {e}")


# Файлова система - блокуюча, тому я використала run_in_executor для паралелізму.
# Також залучила обробку помилок за рахунок огортання операції з try... except.
async def copy_file(file_path: Path, output_folder: Path, semaphore: asyncio.Semaphore):  
    async with semaphore:
        loop = asyncio.get_running_loop()

        ext = file_path.suffix[1:] if file_path.suffix else "no_ext"
        target_dir = output_folder / ext

        try:
            target_dir.mkdir(parents=True, exist_ok=True)

            unique_name = f"{file_path.stem}_{uuid4().hex}{file_path.suffix}"
            target_file = target_dir / unique_name

            await loop.run_in_executor(
                None, shutil.copy, file_path, target_file
            )
        except Exception as e:
            logging.error(f"Error copying {file_path}: {e}")


# Основна функція та обробка додаткових помилок
async def main():
    args = parse_args()

    source = Path(args.source)
    output = Path(args.output)
  
    if not source.exists() or not source.is_dir():
        logging.error(f"Source folder does not exist: {source}")
        return
  
    output.mkdir(parents=True, exist_ok=True)
  
    await read_folder(source, output, copy_semaphore)

if __name__ == "__main__":
    asyncio.run(main())