ДЗ2, задание 045-B. Реальная конфигурация и измерения.
profiles/A,B: сохранённые файлы эталонов; export: измерения, переходы, журналы, полнота, обновление и холодный запуск. configuration: unit, профиль B, служба и сценарии.
Повторение на чистой учебной ALT: python3 hw2_setup.py; /root/hw2/control.py rollback; настоящая перезагрузка; control.py detect; control.py restore; apt-get update; control.py update; выключение/включение; control.py cold. Не запускать setup повторно поверх завершённой работы. Для update нужна новая версия curl в официальном репозитории; исходный опыт 8.20.0 → 8.23.0.
Снимки VMware: homework-clean, homework-1-final, homework-2-final. Пароли и закрытые ключи не включены.
