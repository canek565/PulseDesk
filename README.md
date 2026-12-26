# PulseDesk
Диспетчер задач для Linux с русским интерфейсом в стиле Windows 11. Python 3 и GTK 3.

Поиск и сортировка процессов, сигналы STOP, CONT, TERM и KILL, установка nice 10, запуск программ, графики ЦП, памяти, сети и дисков за 60 отсчётов. Журнал времени ЦП ведётся с запуска приложения. Есть сворачиваемая панель, светлая и тёмная темы, анимация переходов и значок StatusNotifierItem для KDE. Закрытие окна завершает программу.

## Установка
Скачайте один пакет из [релиза](https://github.com/canek565/PulseDesk/releases/tag/v1.0.0) и выполните соответствующую команду в папке загрузки.

Debian / Ubuntu
```sh
sudo apt install ./pulsedesk_1.0.0-1_all.deb
```
Arch / CachyOS
```sh
sudo pacman -U ./pulsedesk-1.0.0-1-any.pkg.tar.zst
```
Flatpak x86_64 с GNOME Platform 50
```sh
flatpak install --user ./PulseDesk.flatpak
flatpak run io.github.canek565.PulseDesk
```

**Разрешения Flatpak.** Для чтения /proc, управления процессами, службами и запуска задач версия Flatpak использует org.freedesktop.Flatpak и flatpak-spawn --host. Это разрешение позволяет выполнять команды вне песочницы с правами пользователя. На основной системе нужен python3.

## Ограничения
Группы процессов и значки определяются по совпадению имени процесса с установленными приложениями. Для неизвестных процессов используется стандартный значок. В Flatpak список доступных значков ограничен. Автозагрузка показывает файлы XDG на момент запуска и флаг Hidden, без редактирования и проверки условий рабочего стола. Службы ограничены systemd --user. Доля ЦП считается от суммарной мощности всех ядер. Сумма RSS может учитывать общие страницы несколько раз. GPU не отслеживается. Доступность лотка зависит от окружения. Приложение не требует запуска от root.

## Из исходников
Для запуска нужны Python 3, PyGObject, GTK 3 и поддержка Cairo для PyGObject. Выполните `python3 pulsedesk.py`. Для установки в домашнюю папку выполните `PREFIX="$HOME/.local" sh install.sh`. Для сборки пакета используйте `makepkg` или `bash build-deb.sh`. Для Flatpak установите SDK GNOME 50 и выполните из чистой копии исходников
```sh
flatpak-builder --state-dir=../state --repo=../repo ../build io.github.canek565.PulseDesk.yml
flatpak build-bundle ../repo ../PulseDesk.flatpak io.github.canek565.PulseDesk
```
