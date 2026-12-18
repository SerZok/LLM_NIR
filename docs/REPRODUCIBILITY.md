# Воспроизведение

Из корня проекта в PowerShell. Нужны запущенные локальные Ollama и Docker с Linux-контейнерами. Python использует только стандартную библиотеку. Проверьте digest перед запуском. Если образ отсутствует, сборка по Dockerfile.gtest требует сети и может дать другую версию пакета.

```powershell
docker images
ollama list
python -m unittest
python verify_references.py
python study.py --smoke --seeds 42
python study.py --seeds 42 43 44
python study.py --seeds 45 46
$series = foreach ($seed in 42,43,44,45,46) {
    (Get-ChildItem runs -Directory -Filter "study-$seed-*" | Sort-Object Name -Descending | Select-Object -First 1).FullName
}
python study_report.py runs/report @series
python verify_study.py runs/report @series
python study_extra.py $series[0] runs/extension
foreach ($b in 1,2,3,5) { python study_report.py "runs/budget-$b" "runs/extension/$b" }
foreach ($b in 1,2,3,5) { python verify_study.py "runs/budget-$b" "runs/extension/$b" }
```

Используйте свободный путь расширения. Для самостоятельного нового запуска с абляцией предусмотрено `python study.py --ablation --seeds 42`, для иных бюджетов — `--budget 1`, `--budget 3` или `--budget 5`. Исторические tester.py и compare.py имеют другой протокол. Для данного эксперимента используйте только study.py. Отчёт открывается локально через index.html. В каждой новой серии сохранены config.json, вызовы calls.json, model.cpp, исходник с контрактом, XML при завершении GoogleTest, attempt.json, выбор selection.json и результаты контроля. Каталог runs игнорируется Git.

## Зафиксированная среда 18 декабря 2026 года

Для проверки сохранённых результатов без Ollama и Docker распакуйте [архив артефактов](../results/evidence.zip) в отдельный пустой каталог. Сравнение выполняется из корня проекта следующими командами. Проверяющий модуль читает исходники как текст, не исполняя их.

```powershell
Expand-Archive results/evidence.zip -DestinationPath replay-evidence
$saved = (Get-ChildItem replay-evidence/runs -Directory -Filter 'study-*' | Sort-Object Name).FullName
python verify_study.py results/main @saved
foreach ($b in 1,2,3,5) { python verify_study.py "results/budget-$b" "replay-evidence/runs/extra-42/$b" }
```

- Windows 10, сборка 19045, Python 3.13.15, Intel Core i3-12100F, физическая память по CIM 34 055 774 208 байт. AMD Radeon RX 6650 XT. Полный объём VRAM достоверно не определён. Ollama ps показывает размещение 2 163 558 317 байт в видеопамяти.
- Ollama 0.40.10, qwen2.5-coder:3b, GGUF, 3.1B, Q4_K_M, 1 919 912 626 байт. SHA-256 f72c60cabf6237b07f6e632b2c48d533cef25eda2efbd34bed21c5e9c01e6225. Температура 0, num_ctx 4096 при заявленных 32768, num_predict 1024, формат JSON, seed 42, 43, 44, 45 и 46. Остальные параметры по умолчанию. Четыре потока задач.
- Docker Engine 29.10.2, nir-gtest:14.2, ID sha256:cfd9bc9546dcc4c9f96b20d6b3ac1a55c9fbb0921755817bbe6a9901e0cbdca3. g++ 14.2.0, libgtest-dev 1.12.1-0.2. Пользователь 65534, сеть отключена, корневая ФС read-only, tmpfs 128 МиБ, один CPU, 512 МиБ памяти, 64 PID, cap-drop ALL, no-new-privileges. ulimit -f при компиляции 8192, при выполнении 128 для открытой проверки, 1024 для потока 40 401 ответа. timeout 2 с с принудительной остановкой через 1 с, 30 с на контейнер, 180 с сетевой тайм-аут Ollama, 600 с на допуск новых правок одной ветви.
- Базовый Git HEAD f7fa2f7cdab9a8783aaef1400c70dc7da3555597 с локальными дополнениями. Хеши прочитанных в текстовом режиме Python-файлов записаны в config.json на старте каждой серии. Во время эксперимента добавлялись отчётные и проверочные файлы. Код генерации, выбора и проверки был неизменен.
- Полный набор состоит из 24 задач, 24 открытых пар для каждой и 40 401 контрольной пары. Даты, команды и SHA-256 порядка контрольных пар приведены в study.json внутри config каждого запуска. Для точного сравнения используйте сохранённые результаты, поскольку повторная генерация не гарантирует идентичности текста.

