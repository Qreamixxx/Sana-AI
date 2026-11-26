const LS = (() => { try { return localStorage; } catch { return { getItem: () => null, setItem() {} }; } })();
export const LANGS = { en: 'English', ru: 'Русский', kk: 'Қазақша' };
let lang = LS.getItem('lang') || ({ ru: 'ru', kk: 'kk' }[(navigator.language || '').slice(0, 2)] || 'en');
export const getLang = () => lang;
export function setLang(l) { lang = LANGS[l] ? l : 'en'; LS.setItem("lang", lang); document.documentElement.lang = lang; }

const S = {
  // [en, ru, kk]
  app: ['Sana AI', 'Sana AI', 'Sana AI'],
  home: ['Home', 'Главная', 'Басты'], practice: ['Practice', 'Практика', 'Жаттығу'], exam: ['Exam', 'Экзамен', 'Емтихан'],
  books: ['Books', 'Книги', 'Кітаптар'], me: ['Me', 'Профиль', 'Профиль'], dashboard: ['Class', 'Класс', 'Сынып'], admin: ['Admin', 'Админ', 'Әкімші'],
  logout: ['Sign out', 'Выйти', 'Шығу'], back: ['Back', 'Назад', 'Артқа'], save: ['Save', 'Сохранить', 'Сақтау'], cancel: ['Cancel', 'Отмена', 'Бас тарту'],
  delete: ['Delete', 'Удалить', 'Жою'], loading: ['Loading…', 'Загрузка…', 'Жүктелуде…'], error: ['Something went wrong', 'Что-то пошло не так', 'Бір нәрсе дұрыс болмады'],
  // login
  tagline: ['Practise real-life maths problems in the PISA style, with a private AI tutor that runs on your own network.',
    'Решай жизненные задачи в стиле PISA с приватным ИИ-репетитором, который работает в твоей сети.',
    'PISA стиліндегі өмірлік есептерді өз желіңдегі жеке ЖИ репетиторымен шеш.'],
  yourName: ['Your name or nickname', 'Твоё имя или ник', 'Атың немесе лақап атың'],
  classCode: ['Class code (optional)', 'Код класса (необязательно)', 'Сынып коды (міндетті емес)'],
  pin: ['PIN', 'PIN-код', 'PIN-код'], pinHint: ['Optional PIN, 4–8 digits (protects your progress)', 'PIN (по желанию), 4–8 цифр — защищает твой прогресс', 'PIN (қалауынша), 4–8 сан — прогресіңді қорғайды'],
  start: ['Start', 'Начать', 'Бастау'], iAmTeacher: ['I am a teacher', 'Я учитель', 'Мен мұғаліммін'], iAmAdmin: ['Administrator', 'Администратор', 'Әкімші'],
  existsAsk: ['A profile with this name already exists and has no PIN. Is it you?', 'Профиль с таким именем уже есть, и у него нет PIN. Это ты?', 'Мұндай атпен профиль бар, оның PIN-коды жоқ. Бұл сенсің бе?'],
  yesMe: ['Yes, it\'s me', 'Да, это я', 'Иә, бұл мен'], pickOther: ['Choose another name', 'Выбрать другое имя', 'Басқа ат таңдау'],
  needPin: ['This profile is protected. Enter your PIN.', 'Профиль защищён. Введи PIN.', 'Профиль қорғалған. PIN енгіз.'],
  locked: ['Too many wrong tries. Try again in {n} min.', 'Слишком много неверных попыток. Повтори через {n} мин.', 'Қате әрекет көп. {n} минуттан кейін қайталаңыз.'],
  // home
  hi: ['Hi, {name} 👋', 'Привет, {name} 👋', 'Сәлем, {name} 👋'],
  adaptive: ['▶ Adaptive practice', '▶ Адаптивная практика', '▶ Бейімделгіш жаттығу'],
  reviewDue: ['🔁 Review ({n} due)', '🔁 Повторение ({n})', '🔁 Қайталау ({n})'],
  estLevel: ['est. level', 'оценка уровня', 'болжам деңгей'], of6: ['of 6', 'из 6', '6-дан'],
  levelNote: ['An informal estimate, not an official PISA score', 'Неофициальная оценка, не балл PISA', 'Бейресми баға, PISA балы емес'],
  areas: ['Content areas', 'Разделы', 'Бөлімдер'], notStarted: ['Not started', 'Не начато', 'Басталмаған'],
  correctOf: ['{a}/{b} correct', '{a}/{b} верно', '{a}/{b} дұрыс'],
  streakDays: ['{n}-day streak', 'Серия: {n} дн.', 'Қатарынан {n} күн'],
  weakSpots: ['Common slips', 'Частые ошибки', 'Жиі қателер'],
  aiOk: ['AI tutor connected', 'ИИ-репетитор подключён', 'ЖИ репетитор қосылған'],
  quantity: ['Quantity', 'Количество', 'Шама'], change: ['Change & relationships', 'Изменения и зависимости', 'Өзгеріс және тәуелділік'],
  space: ['Space & shape', 'Пространство и форма', 'Кеңістік және пішін'], data: ['Uncertainty & data', 'Неопределённость и данные', 'Белгісіздік және деректер'],
  quantityB: ['Prices, percentages, scales, estimation', 'Цены, проценты, масштаб, оценка', 'Баға, пайыз, масштаб, бағалау'],
  changeB: ['Plans, speed, patterns, graphs', 'Тарифы, скорость, закономерности, графики', 'Тарифтер, жылдамдық, заңдылық, графиктер'],
  spaceB: ['Floor plans, volumes, ladders, shadows', 'Планы, объёмы, лестницы, тени', 'Жоспарлар, көлем, баспалдақ, көлеңке'],
  dataB: ['Averages, probability, charts', 'Среднее, вероятность, диаграммы', 'Орташа, ықтималдық, диаграммалар'],
  // practice
  hint: ['Hint', 'Подсказка', 'Кеңес'], moreHelp: ['More help from AI', 'Ещё помощь от ИИ', 'ЖИ-дан көбірек көмек'],
  check: ['Check', 'Проверить', 'Тексеру'], next: ['Next problem', 'Следующая задача', 'Келесі есеп'], nextQ: ['Next question', 'Следующий вопрос', 'Келесі сұрақ'],
  showSolution: ['Show solution', 'Показать решение', 'Шешімін көрсету'], solution: ['Solution', 'Решение', 'Шешімі'],
  yourAnswer: ['Your answer', 'Твой ответ', 'Жауабың'], typeNumber: ['Enter a number', 'Введи число', 'Сан енгіз'],
  correct: ['Correct! 🎉', 'Верно! 🎉', 'Дұрыс! 🎉'], notYet: ['Not quite — try again.', 'Пока неверно — попробуй ещё.', 'Әзірге қате — тағы байқап көр.'],
  wrongChoice: ['Not this one. The correct answer was: {a}', 'Нет. Правильный ответ: {a}', 'Бұл емес. Дұрыс жауап: {a}'],
  pickOne: ['Choose one answer — you get one try.', 'Выбери один вариант — попытка одна.', 'Бір жауап таңда — бір ғана мүмкіндік.'],
  answerWas: ['Answer: {a}', 'Ответ: {a}', 'Жауабы: {a}'], reviewTag: ['Review', 'Повторение', 'Қайталау'],
  reviewNote: ['You missed a problem like this before — try again!', 'Ты ошибся в такой задаче раньше — попробуй снова!', 'Бұрын осындай есепті қателескенсің — қайта көр!'],
  unitPart: ['Question {a} of {b}', 'Вопрос {a} из {b}', '{a}/{b}-сұрақ'],
  askTutor: ['Ask the tutor about this problem…', 'Спроси репетитора об этой задаче…', 'Репетиторға осы есеп туралы сұра…'],
  send: ['Send', 'Отправить', 'Жіберу'], tutorTitle: ['AI tutor', 'ИИ-репетитор', 'ЖИ репетитор'],
  tutorIntro: ['I won\'t give the final answer, but I\'ll help you get there. Press “Hint” or ask me.', 'Я не назову готовый ответ, но помогу дойти до него. Нажми «Подсказка» или спроси.', 'Дайын жауапты айтпаймын, бірақ жеткізуге көмектесемін. «Кеңес» бас немесе сұра.'],
  rateUp: ['Helpful', 'Помогло', 'Көмектесті'], rateDown: ['Not helpful', 'Не помогло', 'Көмектеспеді'],
  sources: ['Sources:', 'Источники:', 'Дереккөздер:'], page: ['p.', 'стр.', 'б.'],
  // exam
  examTitle: ['Practice exam', 'Пробный экзамен', 'Сынақ емтихан'],
  examIntro: ['About 14 mixed questions (12–16), 30 minutes. No hints, no tutor and no feedback until you finish. Each answer is final once saved. Then you get an estimated level (1–6) and a review of every question.',
    'Около 14 вопросов (12–16), 30 минут. Без подсказок, репетитора и проверки до конца. Сохранённый ответ изменить нельзя. Потом — оценка уровня (1–6) и разбор каждого вопроса.',
    'Шамамен 14 сұрақ (12–16), 30 минут. Аяқтағанша кеңес, репетитор және тексеру жоқ. Сақталған жауап өзгермейді. Сосын деңгей бағасы (1–6) және әр сұрақтың талдауы.'],
  examStart: ['Start exam', 'Начать экзамен', 'Емтиханды бастау'], examResume: ['Resume exam', 'Продолжить экзамен', 'Емтиханды жалғастыру'],
  examFinish: ['Finish exam', 'Завершить экзамен', 'Емтиханды аяқтау'], examSaved: ['Saved ✓', 'Сохранено ✓', 'Сақталды ✓'],
  examConfirm: ['Finish now? Unanswered questions count as wrong.', 'Завершить? Вопросы без ответа считаются неверными.', 'Аяқтайсыз ба? Жауапсыз сұрақтар қате саналады.'],
  examTimeUp: ['Time is up!', 'Время вышло!', 'Уақыт бітті!'], resultLevel: ['Estimated level', 'Оценка уровня', 'Болжам деңгей'],
  score: ['Score', 'Результат', 'Нәтиже'], yourGiven: ['Your answer', 'Твой ответ', 'Сенің жауабың'], blank: ['(no answer)', '(нет ответа)', '(жауап жоқ)'],
  pastExams: ['Past exams', 'Прошлые экзамены', 'Бұрынғы емтихандар'],
  // books
  booksTitle: ['Textbooks', 'Учебники', 'Оқулықтар'], schoolLib: ['School library', 'Библиотека школы', 'Мектеп кітапханасы'], classLib: ['Class textbooks', 'Учебники класса', 'Сынып оқулықтары'],
  noBooks: ['No books yet.', 'Книг пока нет.', 'Әзірге кітап жоқ.'], searchBooks: ['Search the textbooks…', 'Поиск по учебникам…', 'Оқулықтардан іздеу…'],
  search: ['Search', 'Найти', 'Іздеу'], noResults: ['Nothing found.', 'Ничего не найдено.', 'Ештеңе табылмады.'],
  upload: ['Upload book (PDF/TXT)', 'Загрузить книгу (PDF/TXT)', 'Кітап жүктеу (PDF/TXT)'], indexing: ['Indexing…', 'Индексация…', 'Индекстеу…'],
  ownOnly: ['Use only my class books (hide the school library from my students)', 'Только книги моего класса (скрыть библиотеку школы)', 'Тек менің сынып кітаптарым (мектеп кітапханасын жасыру)'],
  // me
  language: ['Language', 'Язык', 'Тіл'], setPin: ['Set / change PIN', 'Задать / сменить PIN', 'PIN орнату / ауыстыру'], removePin: ['Remove PIN', 'Убрать PIN', 'PIN жою'],
  currentPin: ['Current PIN', 'Текущий PIN', 'Қазіргі PIN'], newPin: ['New PIN (4–8 digits)', 'Новый PIN (4–8 цифр)', 'Жаңа PIN (4–8 сан)'], saved: ['Saved', 'Сохранено', 'Сақталды'],
  myClass: ['Class', 'Класс', 'Сынып'], noClass: ['No class (own library: school books only)', 'Без класса (только книги школы)', 'Сыныпсыз (тек мектеп кітаптары)'],
  // teacher
  teacherArea: ['Teacher area', 'Кабинет учителя', 'Мұғалім бөлмесі'], createClass: ['Create a class', 'Создать класс', 'Сынып құру'],
  className: ['Class name (e.g. 9B)', 'Название класса (напр. 9Б)', 'Сынып атауы (мыс. 9Б)'], teacherPin: ['Teacher PIN (4–8 digits)', 'PIN учителя (4–8 цифр)', 'Мұғалім PIN-і (4–8 сан)'],
  login: ['Sign in', 'Войти', 'Кіру'], shareCode: ['Class code for students:', 'Код класса для учеников:', 'Оқушыларға арналған сынып коды:'],
  student: ['Student', 'Ученик', 'Оқушы'], lastSeen: ['Last seen', 'Был(а)', 'Соңғы кіру'], done: ['Done', 'Решено', 'Орындалды'], accuracy: ['Correct', 'Верно', 'Дұрыс'],
  skills: ['Skills', 'Навыки', 'Дағдылар'], slips: ['Frequent slips', 'Частые ошибки', 'Жиі қателер'], actions: ['Actions', 'Действия', 'Әрекеттер'],
  resetPin: ['Reset PIN', 'Сбросить PIN', 'PIN-ді қалпына келтіру'], exportData: ['Export', 'Экспорт', 'Экспорт'], noStudents: ['No students have joined yet.', 'Учеников пока нет.', 'Әзірге оқушы жоқ.'],
  confirmDel: ['Delete this student and all their data?', 'Удалить ученика и все его данные?', 'Оқушыны және оның барлық деректерін жою керек пе?'],
  changeTeacherPin: ['Change teacher PIN', 'Сменить PIN учителя', 'Мұғалім PIN-ін ауыстыру'], never: ['never', 'никогда', 'ешқашан'],
  tutorFeedback: ['Tutor feedback', 'Отзывы о репетиторе', 'Репетитор туралы пікір'],
  // admin
  adminArea: ['Administrator', 'Администратор', 'Әкімші'], setAdminPw: ['Set administrator password (8+ characters)', 'Задайте пароль администратора (от 8 символов)', 'Әкімші құпиясөзін орнатыңыз (8+ таңба)'],
  adminSetupLocal: ['Open this page on the PC that runs the server to set the password.', 'Откройте эту страницу на ПК, где запущен сервер, чтобы задать пароль.', 'Құпиясөзді орнату үшін серверді іске қосқан ДК-де ашыңыз.'],
  password: ['Password', 'Пароль', 'Құпиясөз'], aiServer: ['AI server', 'ИИ-сервер', 'ЖИ сервері'], llmUrl: ['LLM address', 'Адрес LLM', 'LLM мекенжайы'],
  model: ['Model', 'Модель', 'Модель'], auto: ['auto', 'авто', 'авто'], embedModel: ['Search (embedding) model', 'Модель поиска (эмбеддинги)', 'Іздеу моделі (эмбеддинг)'],
  apiKey: ['API key (optional)', 'API-ключ (необязательно)', 'API кілті (міндетті емес)'], ctxTokens: ['Context window (tokens)', 'Окно контекста (токены)', 'Контекст терезесі (токен)'],
  concurrent: ['Parallel answers', 'Параллельных ответов', 'Параллель жауап'], connected: ['Connected', 'Подключено', 'Қосылған'], notConnected: ['Not reachable', 'Недоступно', 'Қолжетімсіз'],
  scan: ['Scan my network', 'Сканировать сеть', 'Желіні сканерлеу'],
  scanNote: ['This probes every device on your local network on a few ports. Use it only on a network you own or manage.', 'Проверяет все устройства локальной сети на нескольких портах. Используйте только в своей сети.', 'Жергілікті желідегі барлық құрылғыны бірнеше порт бойынша тексереді. Тек өз желіңізде қолданыңыз.'],
  use: ['Use', 'Выбрать', 'Таңдау'], noneFound: ['Nothing found.', 'Ничего не найдено.', 'Ештеңе табылмады.'],
  classesAll: ['All classes', 'Все классы', 'Барлық сыныптар'], backup: ['Back up the database now', 'Сделать резервную копию', 'Қазір сақтық көшірме жасау'],
  changePw: ['Change password', 'Сменить пароль', 'Құпиясөзді ауыстыру'], phoneUrl: ['Open on phones:', 'Для телефонов:', 'Телефондарға:'],
  students: ['Students', 'Ученики', 'Оқушылар'], queue: ['Waiting for AI', 'В очереди к ИИ', 'ЖИ кезегінде'],
};
export function t(key, vars = {}) {
  const row = S[key];
  const s = row ? (row[{ en: 0, ru: 1, kk: 2 }[lang]] ?? row[0]) : key;
  return s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '');
}
if (typeof document !== "undefined") document.documentElement.lang = lang;
