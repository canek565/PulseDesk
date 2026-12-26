"""PulseDesk interface translations."""
from pathlib import Path
from gi.repository import GLib
import re

languages=['Русский','English','Українська','Deutsch','Español','Français','Italiano','Português','Polski','Türkçe','简体中文','日本語']
codes=['ru','en','uk','de','es','fr','it','pt','pl','tr','zh','ja']
config=Path(GLib.get_user_config_dir())/'pulsedesk-language'
def selected():
    code=config.read_text().strip() if config.exists() else 'ru'
    return codes.index(code) if code in codes else 0

primary="""Диспетчер задач|Процессы|Производительность|Журнал приложений|Автозагрузка приложений|Пользователи|Подробности|Службы|Параметры|Язык|Оформление|Системная тема|Светлая тема|Тёмная тема|Океан|Лес|Слива|Графит|Приостановить мониторинг|Анимация переходов|Имя, PID или пользователь|Запустить новую задачу|Имя|Состояние|ЦП|Память|Диск|Сеть|Пользователь|Приложения|Фоновые процессы|Приостановить|Продолжить|Снизить приоритет|Завершить|Принудительно|Запустить|Остановить|Перезапустить|Отмена|Работает|Ожидание|Пауза|Простой|Системный диск|Доступно|Обновление раз в секунду
Task Manager|Processes|Performance|App history|Startup apps|Users|Details|Services|Settings|Language|Appearance|System theme|Light|Dark|Ocean|Forest|Plum|Graphite|Pause monitoring|Transition animations|Name, PID or user|Run new task|Name|Status|CPU|Memory|Disk|Network|User|Apps|Background processes|Suspend|Resume|Lower priority|End task|Force quit|Start|Stop|Restart|Cancel|Running|Waiting|Paused|Idle|System drive|Available|Updates every second
Диспетчер завдань|Процеси|Продуктивність|Журнал програм|Автозапуск програм|Користувачі|Докладно|Служби|Налаштування|Мова|Оформлення|Системна тема|Світла|Темна|Океан|Ліс|Слива|Графіт|Призупинити моніторинг|Анімація переходів|Ім’я, PID або користувач|Запустити нове завдання|Ім’я|Стан|ЦП|Пам’ять|Диск|Мережа|Користувач|Програми|Фонові процеси|Призупинити|Продовжити|Знизити пріоритет|Завершити|Примусово|Запустити|Зупинити|Перезапустити|Скасувати|Працює|Очікування|Пауза|Простій|Системний диск|Доступно|Оновлення щосекунди
Task-Manager|Prozesse|Leistung|App-Verlauf|Autostart|Benutzer|Details|Dienste|Einstellungen|Sprache|Darstellung|Systemdesign|Hell|Dunkel|Ozean|Wald|Pflaume|Graphit|Überwachung pausieren|Übergänge animieren|Name, PID oder Benutzer|Neuen Task ausführen|Name|Status|CPU|Arbeitsspeicher|Datenträger|Netzwerk|Benutzer|Apps|Hintergrundprozesse|Anhalten|Fortsetzen|Priorität senken|Task beenden|Erzwingen|Starten|Stoppen|Neu starten|Abbrechen|Aktiv|Wartend|Pausiert|Leerlauf|Systemlaufwerk|Verfügbar|Aktualisierung jede Sekunde
Administrador de tareas|Procesos|Rendimiento|Historial de aplicaciones|Aplicaciones de inicio|Usuarios|Detalles|Servicios|Configuración|Idioma|Apariencia|Tema del sistema|Claro|Oscuro|Océano|Bosque|Ciruela|Grafito|Pausar supervisión|Animar transiciones|Nombre, PID o usuario|Ejecutar nueva tarea|Nombre|Estado|CPU|Memoria|Disco|Red|Usuario|Aplicaciones|Procesos en segundo plano|Suspender|Reanudar|Bajar prioridad|Finalizar|Forzar cierre|Iniciar|Detener|Reiniciar|Cancelar|En ejecución|En espera|En pausa|Inactivo|Disco del sistema|Disponible|Actualización cada segundo
Gestionnaire des tâches|Processus|Performances|Historique des applications|Applications au démarrage|Utilisateurs|Détails|Services|Paramètres|Langue|Apparence|Thème système|Clair|Sombre|Océan|Forêt|Prune|Graphite|Suspendre la surveillance|Animer les transitions|Nom, PID ou utilisateur|Exécuter une nouvelle tâche|Nom|État|Processeur|Mémoire|Disque|Réseau|Utilisateur|Applications|Processus en arrière-plan|Suspendre|Reprendre|Réduire la priorité|Terminer|Forcer l’arrêt|Démarrer|Arrêter|Redémarrer|Annuler|En cours|En attente|En pause|Inactif|Disque système|Disponible|Actualisation chaque seconde
Gestione attività|Processi|Prestazioni|Cronologia app|App di avvio|Utenti|Dettagli|Servizi|Impostazioni|Lingua|Aspetto|Tema di sistema|Chiaro|Scuro|Oceano|Foresta|Prugna|Grafite|Sospendi monitoraggio|Animazioni|Nome, PID o utente|Esegui nuova attività|Nome|Stato|CPU|Memoria|Disco|Rete|Utente|Applicazioni|Processi in background|Sospendi|Riprendi|Riduci priorità|Termina|Forza chiusura|Avvia|Arresta|Riavvia|Annulla|In esecuzione|In attesa|In pausa|Inattivo|Disco di sistema|Disponibile|Aggiornamento ogni secondo
Gerenciador de tarefas|Processos|Desempenho|Histórico de aplicativos|Aplicativos de inicialização|Usuários|Detalhes|Serviços|Configurações|Idioma|Aparência|Tema do sistema|Claro|Escuro|Oceano|Floresta|Ameixa|Grafite|Pausar monitoramento|Animar transições|Nome, PID ou usuário|Executar nova tarefa|Nome|Estado|CPU|Memória|Disco|Rede|Usuário|Aplicativos|Processos em segundo plano|Suspender|Retomar|Reduzir prioridade|Finalizar|Forçar saída|Iniciar|Parar|Reiniciar|Cancelar|Em execução|Aguardando|Pausado|Ocioso|Disco do sistema|Disponível|Atualização a cada segundo
Menedżer zadań|Procesy|Wydajność|Historia aplikacji|Autostart|Użytkownicy|Szczegóły|Usługi|Ustawienia|Język|Wygląd|Motyw systemowy|Jasny|Ciemny|Ocean|Las|Śliwka|Grafit|Wstrzymaj monitorowanie|Animacje przejść|Nazwa, PID lub użytkownik|Uruchom nowe zadanie|Nazwa|Stan|CPU|Pamięć|Dysk|Sieć|Użytkownik|Aplikacje|Procesy w tle|Wstrzymaj|Wznów|Obniż priorytet|Zakończ|Wymuś|Uruchom|Zatrzymaj|Uruchom ponownie|Anuluj|Działa|Oczekuje|Wstrzymano|Bezczynny|Dysk systemowy|Dostępne|Odświeżanie co sekundę
Görev Yöneticisi|İşlemler|Performans|Uygulama geçmişi|Başlangıç uygulamaları|Kullanıcılar|Ayrıntılar|Hizmetler|Ayarlar|Dil|Görünüm|Sistem teması|Açık|Koyu|Okyanus|Orman|Erik|Grafit|İzlemeyi duraklat|Geçiş animasyonları|Ad, PID veya kullanıcı|Yeni görev çalıştır|Ad|Durum|CPU|Bellek|Disk|Ağ|Kullanıcı|Uygulamalar|Arka plan işlemleri|Duraklat|Sürdür|Önceliği düşür|Sonlandır|Zorla kapat|Başlat|Durdur|Yeniden başlat|İptal|Çalışıyor|Bekliyor|Duraklatıldı|Boşta|Sistem diski|Kullanılabilir|Her saniye güncellenir
任务管理器|进程|性能|应用历史记录|启动应用|用户|详细信息|服务|设置|语言|外观|系统主题|浅色|深色|海洋|森林|梅紫|石墨|暂停监控|过渡动画|名称、PID 或用户|运行新任务|名称|状态|CPU|内存|磁盘|网络|用户|应用|后台进程|暂停|恢复|降低优先级|结束任务|强制结束|启动|停止|重新启动|取消|运行中|等待中|已暂停|空闲|系统磁盘|可用|每秒刷新
タスク マネージャー|プロセス|パフォーマンス|アプリの履歴|スタートアップ アプリ|ユーザー|詳細|サービス|設定|言語|外観|システム設定|ライト|ダーク|オーシャン|フォレスト|プラム|グラファイト|監視を一時停止|切り替えアニメーション|名前、PID またはユーザー|新しいタスクを実行|名前|状態|CPU|メモリ|ディスク|ネットワーク|ユーザー|アプリ|バックグラウンド プロセス|一時停止|再開|優先度を下げる|終了|強制終了|開始|停止|再起動|キャンセル|実行中|待機中|一時停止中|アイドル|システムディスク|利用可能|毎秒更新"""
secondary="""Скорость|Логических процессоров|Потоки|Время работы|Использование|Используется|Получено|Отправлено|Чтение|Запись|Ёмкость|Активное время|Тома|Частота|Загрузка ГП|Все сетевые интерфейсы|секунд|Файл|Включено|Отключено|Запустить задачу|Команда и аргументы|нет данных|Пользовательская служба|Время ЦП, с|Приложение с момента запуска PulseDesk|Выберите строку|Выберите отдельный процесс внутри группы
Speed|Logical processors|Threads|Uptime|Usage|In use|Received|Sent|Read|Write|Capacity|Active time|Volumes|Frequency|GPU usage|All network interfaces|seconds|File|Enabled|Disabled|Run task|Command and arguments|no data|User service|CPU time, s|App since PulseDesk started|Select a row|Select a process in the group
Швидкість|Логічних процесорів|Потоки|Час роботи|Використання|Використано|Отримано|Надіслано|Читання|Запис|Місткість|Активний час|Томи|Частота|Завантаження ГП|Усі мережеві інтерфейси|секунд|Файл|Увімкнено|Вимкнено|Запустити завдання|Команда й аргументи|немає даних|Служба користувача|Час ЦП, с|Програма з моменту запуску PulseDesk|Виберіть рядок|Виберіть процес у групі
Geschwindigkeit|Logische Prozessoren|Threads|Betriebszeit|Auslastung|In Verwendung|Empfangen|Gesendet|Lesen|Schreiben|Kapazität|Aktive Zeit|Volumes|Frequenz|GPU-Auslastung|Alle Netzwerkschnittstellen|Sekunden|Datei|Aktiviert|Deaktiviert|Task ausführen|Befehl und Argumente|keine Daten|Benutzerdienst|CPU-Zeit, s|App seit PulseDesk-Start|Zeile auswählen|Prozess in der Gruppe auswählen
Velocidad|Procesadores lógicos|Hilos|Tiempo activo|Uso|En uso|Recibido|Enviado|Lectura|Escritura|Capacidad|Tiempo activo|Volúmenes|Frecuencia|Uso de GPU|Todas las interfaces|segundos|Archivo|Activado|Desactivado|Ejecutar tarea|Comando y argumentos|sin datos|Servicio de usuario|Tiempo de CPU, s|Aplicación desde el inicio de PulseDesk|Selecciona una fila|Selecciona un proceso del grupo
Vitesse|Processeurs logiques|Threads|Temps de fonctionnement|Utilisation|En cours|Reçu|Envoyé|Lecture|Écriture|Capacité|Temps actif|Volumes|Fréquence|Utilisation GPU|Toutes les interfaces|secondes|Fichier|Activé|Désactivé|Exécuter une tâche|Commande et arguments|aucune donnée|Service utilisateur|Temps CPU, s|Application depuis le lancement de PulseDesk|Sélectionnez une ligne|Sélectionnez un processus du groupe
Velocità|Processori logici|Thread|Tempo di attività|Utilizzo|In uso|Ricevuti|Inviati|Lettura|Scrittura|Capacità|Tempo attivo|Volumi|Frequenza|Utilizzo GPU|Tutte le interfacce|secondi|File|Attivato|Disattivato|Esegui attività|Comando e argomenti|nessun dato|Servizio utente|Tempo CPU, s|App dall’avvio di PulseDesk|Seleziona una riga|Seleziona un processo del gruppo
Velocidade|Processadores lógicos|Threads|Tempo ativo|Uso|Em uso|Recebido|Enviado|Leitura|Gravação|Capacidade|Tempo ativo|Volumes|Frequência|Uso da GPU|Todas as interfaces|segundos|Arquivo|Ativado|Desativado|Executar tarefa|Comando e argumentos|sem dados|Serviço do usuário|Tempo de CPU, s|Aplicativo desde o início do PulseDesk|Selecione uma linha|Selecione um processo do grupo
Szybkość|Procesory logiczne|Wątki|Czas pracy|Użycie|W użyciu|Odebrano|Wysłano|Odczyt|Zapis|Pojemność|Czas aktywności|Woluminy|Częstotliwość|Użycie GPU|Wszystkie interfejsy|sekund|Plik|Włączone|Wyłączone|Uruchom zadanie|Polecenie i argumenty|brak danych|Usługa użytkownika|Czas CPU, s|Aplikacja od uruchomienia PulseDesk|Wybierz wiersz|Wybierz proces z grupy
Hız|Mantıksal işlemciler|İş parçacıkları|Çalışma süresi|Kullanım|Kullanılan|Alınan|Gönderilen|Okuma|Yazma|Kapasite|Etkin süre|Birimler|Frekans|GPU kullanımı|Tüm ağ arayüzleri|saniye|Dosya|Etkin|Devre dışı|Görev çalıştır|Komut ve bağımsız değişkenler|veri yok|Kullanıcı hizmeti|CPU süresi, sn|PulseDesk başlangıcından beri uygulama|Bir satır seçin|Gruptan bir işlem seçin
速度|逻辑处理器|线程|运行时间|使用率|使用中|已接收|已发送|读取|写入|容量|活动时间|卷|频率|GPU 使用率|所有网络接口|秒|文件|已启用|已禁用|运行任务|命令和参数|无数据|用户服务|CPU 时间（秒）|自 PulseDesk 启动以来的应用|请选择一行|请选择组中的进程
速度|論理プロセッサ|スレッド|稼働時間|使用率|使用中|受信|送信|読み取り|書き込み|容量|アクティブな時間|ボリューム|周波数|GPU 使用率|すべてのインターフェイス|秒|ファイル|有効|無効|タスクを実行|コマンドと引数|データなし|ユーザーサービス|CPU 時間（秒）|PulseDesk 起動後のアプリ|行を選択してください|グループ内のプロセスを選択してください"""
features="""Включить|Отключить|Мини-монитор|Оборудование и датчики|Копировать PID|Открыть папку|Проверить обновления|Проверять обновления при запуске|Установлена последняя версия|Открыть релиз
Enable|Disable|Mini monitor|Hardware and sensors|Copy PID|Open folder|Check for updates|Check for updates at startup|You are up to date|Open release
Увімкнути|Вимкнути|Міні-монітор|Обладнання та датчики|Копіювати PID|Відкрити теку|Перевірити оновлення|Перевіряти оновлення під час запуску|Версія актуальна|Відкрити реліз
Aktivieren|Deaktivieren|Mini-Monitor|Hardware und Sensoren|PID kopieren|Ordner öffnen|Nach Updates suchen|Beim Start nach Updates suchen|Version ist aktuell|Version öffnen
Activar|Desactivar|Minimonitor|Hardware y sensores|Copiar PID|Abrir carpeta|Buscar actualizaciones|Buscar actualizaciones al iniciar|Versión actualizada|Abrir versión
Activer|Désactiver|Mini-moniteur|Matériel et capteurs|Copier le PID|Ouvrir le dossier|Rechercher des mises à jour|Vérifier les mises à jour au démarrage|Version à jour|Voir la version
Attiva|Disattiva|Mini monitor|Hardware e sensori|Copia PID|Apri cartella|Cerca aggiornamenti|Cerca aggiornamenti all’avvio|Versione aggiornata|Apri versione
Ativar|Desativar|Minimonitor|Hardware e sensores|Copiar PID|Abrir pasta|Verificar atualizações|Verificar atualizações ao iniciar|Versão atualizada|Abrir versão
Włącz|Wyłącz|Minimonitor|Sprzęt i czujniki|Kopiuj PID|Otwórz folder|Sprawdź aktualizacje|Sprawdź aktualizacje przy uruchomieniu|Wersja aktualna|Otwórz wydanie
Etkinleştir|Devre dışı bırak|Mini izleyici|Donanım ve sensörler|PID kopyala|Klasörü aç|Güncellemeleri denetle|Başlangıçta güncellemeleri denetle|Sürüm güncel|Sürümü aç
启用|禁用|迷你监视器|硬件和传感器|复制 PID|打开文件夹|检查更新|启动时检查更新|已是最新版本|查看版本
有効にする|無効にする|ミニモニター|ハードウェアとセンサー|PID をコピー|フォルダーを開く|更新を確認|起動時に更新を確認|最新バージョンです|リリースを開く"""
extra="""Завершить дерево|История нагрузки|Уведомления и графики|ЦП в лотке|Плавные графики|Уведомления|Установить и перезапустить
End process tree|Resource history|Alerts and graphs|CPU in tray|Smooth graphs|Notifications|Install and restart
Завершити дерево|Історія навантаження|Сповіщення та графіки|ЦП у треї|Плавні графіки|Сповіщення|Встановити й перезапустити
Prozessbaum beenden|Lastverlauf|Hinweise und Diagramme|CPU im Infobereich|Fließende Diagramme|Benachrichtigungen|Installieren und neu starten
Finalizar árbol|Historial de uso|Avisos y gráficos|CPU en la bandeja|Gráficos fluidos|Avisos|Instalar y reiniciar
Terminer l’arborescence|Historique des ressources|Alertes et graphiques|CPU dans la barre|Graphiques fluides|Notifications|Installer et redémarrer
Termina albero|Cronologia risorse|Avvisi e grafici|CPU nel vassoio|Grafici fluidi|Notifiche|Installa e riavvia
Encerrar árvore|Histórico de uso|Alertas e gráficos|CPU na bandeja|Gráficos suaves|Notificações|Instalar e reiniciar
Zakończ drzewo|Historia obciążenia|Alerty i wykresy|CPU w zasobniku|Płynne wykresy|Powiadomienia|Zainstaluj i uruchom ponownie
İşlem ağacını sonlandır|Kaynak geçmişi|Bildirim ve grafikler|Tepside CPU|Akıcı grafikler|Bildirimler|Yükle ve yeniden başlat
结束进程树|资源历史|通知和图表|托盘 CPU|平滑图表|通知|安装并重新启动
プロセスツリーを終了|負荷履歴|通知とグラフ|トレイに CPU 表示|滑らかなグラフ|通知|インストールして再起動"""
palette_names="""Песок|Лёд|Сакура|Закат|Контраст
Sand|Ice|Sakura|Sunset|Contrast
Пісок|Лід|Сакура|Захід сонця|Контраст
Sand|Eis|Kirschblüte|Abendrot|Kontrast
Arena|Hielo|Sakura|Atardecer|Contraste
Sable|Glace|Sakura|Crépuscule|Contraste
Sabbia|Ghiaccio|Sakura|Tramonto|Contrasto
Areia|Gelo|Sakura|Pôr do sol|Contraste
Piasek|Lód|Sakura|Zachód|Kontrast
Kum|Buz|Sakura|Gün batımı|Kontrast
沙色|冰蓝|樱花|日落|高对比度
砂|氷|桜|夕焼け|コントラスト"""
effects="""Прозрачность и размытие|Прозрачность|Размытие|Копировать для Steam
Transparency and blur|Transparency|Blur|Copy for Steam
Прозорість і розмиття|Прозорість|Розмиття|Копіювати для Steam
Transparenz und Unschärfe|Transparenz|Unschärfe|Für Steam kopieren
Transparencia y desenfoque|Transparencia|Desenfoque|Copiar para Steam
Transparence et flou|Transparence|Flou|Copier pour Steam
Trasparenza e sfocatura|Trasparenza|Sfocatura|Copia per Steam
Transparência e desfoque|Transparência|Desfoque|Copiar para Steam
Przezroczystość i rozmycie|Przezroczystość|Rozmycie|Kopiuj dla Steam
Saydamlık ve bulanıklık|Saydamlık|Bulanıklık|Steam için kopyala
透明度和模糊|透明度|模糊|复制到 Steam
透明度とぼかし|透明度|ぼかし|Steam 用にコピー"""
tables=[{} for _ in languages]
for block in (primary,secondary,features,extra,palette_names,effects):
    rows=[line.split('|') for line in block.splitlines()]
    assert len(rows)==len(tables)
    for i,row in enumerate(rows):
        assert len(row)==len(rows[0]),(i,len(row))
        tables[i].update(zip(rows[0],row))
for t in tables[1:]:
    t.update({'МиБ':'MiB','ГиБ':'GiB','МБ':'MB','Мбит':'Mbit','/с':'/s','ГГц':'GHz','МГц':'MHz','ГП':'GPU','Статус':t['Состояние'],'Состояние XDG':'XDG · '+t['Состояние'],'Сеть • приём и передача':t['Сеть'],'Диски • чтение и запись':t['Диск'],'Диски':t['Диск'],'сеть':t['Сеть'],'процессов':t['Процессы'],'из':'/','Подстатус':t['Состояние']+' (sub)','Нет данных':t['нет данных'],'Видеопамять':'VRAM','Температура':'°C','Встроенная графика':'iGPU','Графика Intel':'Intel GPU','Старт, такты':'Start (ticks)','Прочитано':t['Чтение'],'Записано':t['Запись'],'Ввод-вывод':'I/O','Зомби':'Zombie','максимум шкалы':'max'})
pattern=re.compile('|'.join(map(re.escape,sorted(tables[1],key=len,reverse=True))))
current=selected()
def tr(text):
    if current==0:return text
    return pattern.sub(lambda m:tables[current][m[0]],text)
