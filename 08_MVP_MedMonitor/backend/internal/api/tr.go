package api

import (
	"fmt"
	"net/http"
	"regexp"
	"strings"
	"unicode"
)

func reportLang(r *http.Request) string {
	if r.URL.Query().Get("lang") == "en" {
		return "en"
	}
	return "ru"
}

var ruTranslit = map[rune]string{
	'А': "A", 'Б': "B", 'В': "V", 'Г': "G", 'Д': "D", 'Е': "E", 'Ё': "E",
	'Ж': "Zh", 'З': "Z", 'И': "I", 'Й': "Y", 'К': "K", 'Л': "L", 'М': "M",
	'Н': "N", 'О': "O", 'П': "P", 'Р': "R", 'С': "S", 'Т': "T", 'У': "U",
	'Ф': "F", 'Х': "Kh", 'Ц': "Ts", 'Ч': "Ch", 'Ш': "Sh", 'Щ': "Shch",
	'Ъ': "", 'Ы': "Y", 'Ь': "", 'Э': "E", 'Ю': "Yu", 'Я': "Ya",
	'а': "a", 'б': "b", 'в': "v", 'г': "g", 'д': "d", 'е': "e", 'ё': "e",
	'ж': "zh", 'з': "z", 'и': "i", 'й': "y", 'к': "k", 'л': "l", 'м': "m",
	'н': "n", 'о': "o", 'п': "p", 'р': "r", 'с': "s", 'т': "t", 'у': "u",
	'ф': "f", 'х': "kh", 'ц': "ts", 'ч': "ch", 'ш': "sh", 'щ': "shch",
	'ъ': "", 'ы': "y", 'ь': "", 'э': "e", 'ю': "yu", 'я': "ya",
	'№': "#", '«': "\"", '»': "\"",
}

func translitRuToEn(s string) string {
	if s == "" {
		return s
	}
	var b strings.Builder
	b.Grow(len(s))
	for _, ch := range s {
		if rep, ok := ruTranslit[ch]; ok {
			b.WriteString(rep)
		} else {
			b.WriteRune(ch)
		}
	}
	return b.String()
}

func hasCyrillic(s string) bool {
	for _, r := range s {
		if unicode.In(r, unicode.Cyrillic) {
			return true
		}
	}
	return false
}

var drugEnMap = map[string]string{
	"Лизиноприл":                          "Lisinopril",
	"Бисопролол":                          "Bisoprolol",
	"Аторвастатин":                        "Atorvastatin",
	"Ацетилсалициловая кислота":           "Acetylsalicylic acid",
	"Метформин":                           "Metformin",
	"Левотироксин натрия":                 "Levothyroxine sodium",
	"Апиксабан":                           "Apixaban",
	"Амлодипин":                           "Amlodipine",
	"Индапамид":                           "Indapamide",
	"Нитроглицерин":                       "Nitroglycerin",
	"Парацетамол":                         "Paracetamol",
	"Ибупрофен":                           "Ibuprofen",
	"Цетиризин":                           "Cetirizine",
	"Омепразол":                           "Omeprazole",
	"Колекальциферол (витамин D3)":        "Colecalciferol (Vitamin D3)",
	"Эналаприл":                           "Enalapril",
	"Лозартан":                            "Losartan",
	"Валсартан":                           "Valsartan",
	"Метопролол":                          "Metoprolol",
	"Периндоприл":                         "Perindopril",
	"Рамиприл":                            "Ramipril",
	"Фуросемид":                           "Furosemide",
	"Спиронолактон":                       "Spironolactone",
	"Торасемид":                           "Torasemide",
	"Клопидогрел":                         "Clopidogrel",
	"Ривароксабан":                        "Rivaroxaban",
	"Розувастатин":                        "Rosuvastatin",
	"Кордарон (амиодарон)":                "Cordarone (amiodarone)",
	"Гликлазид":                           "Gliclazide",
	"Дапаглифлозин":                       "Dapagliflozin",
	"Эмпаглифлозин":                       "Empagliflozin",
	"Ситаглиптин":                         "Sitagliptin",
	"Пантопразол":                         "Pantoprazole",
	"Эзомепразол":                         "Esomeprazole",
	"Дротаверин":                          "Drotaverine",
	"Лоперамид":                           "Loperamide",
	"Урсодезоксихолевая кислота":          "Ursodeoxycholic acid",
	"Амоксициллин":                        "Amoxicillin",
	"Амоксициллин + клавулановая кислота": "Amoxicillin + clavulanic acid",
	"Азитромицин":                         "Azithromycin",
	"Цефуроксим":                          "Cefuroxime",
	"Амброксол":                           "Ambroxol",
	"Ацетилцистеин":                       "Acetylcysteine",
	"Лоратадин":                           "Loratadine",
	"Дезлоратадин":                        "Desloratadine",
	"Нимесулид":                           "Nimesulide",
	"Диклофенак":                          "Diclofenac",
	"Магний + пиридоксин (Магне B6)":      "Magnesium + pyridoxine (Magne B6)",
	"Небиволол":                           "Nebivolol",
	"Верапамил":                           "Verapamil",
	"Симвастатин":                         "Simvastatin",
	"Варфарин":                            "Warfarin",
	"Глимепирид":                          "Glimepiride",
	"Мелоксикам":                          "Meloxicam",
	"Кетопрофен":                          "Ketoprofen",
	"Ципрофлоксацин":                      "Ciprofloxacin",
	"Флуконазол":                          "Fluconazole",
	"Панкреатин":                          "Pancreatin",
	"Бетагистин":                          "Betahistine",
	"Пирацетам":                           "Piracetam",
}

func trDrug(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	if v, ok := drugEnMap[s]; ok {
		return v
	}
	// Попытка перевести составную строку вида "<Препарат> <дозировка>"
	out := s
	for ru, en := range drugEnMap {
		if strings.Contains(out, ru) {
			out = strings.ReplaceAll(out, ru, en)
		}
	}
	out = trUnitText(out, lang)
	if hasCyrillic(out) {
		return translitRuToEn(out)
	}
	return out
}

var formEnMap = map[string]string{
	"таблетки покрытые оболочкой":  "film-coated tablets",
	"таблетки кишечнорастворимые":  "enteric-coated tablets",
	"таблетки подъязычные":         "sublingual tablets",
	"таблетки с модиф. высвоб.":    "modified-release tablets",
	"таблетки шипучие":             "effervescent tablets",
	"таблетки ретард":              "retard tablets",
	"таблетки":                     "tablets",
	"капсулы":                      "capsules",
	"капли":                        "drops",
	"спрей":                        "spray",
	"гель":                         "gel",
	"мазь":                         "ointment",
	"порошок":                      "powder",
	"раствор":                      "solution",
	"сироп":                        "syrup",
	"суппозитории":                 "suppositories",
}

func trFormText(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	if v, ok := formEnMap[strings.ToLower(strings.TrimSpace(s))]; ok {
		return v
	}
	return translitRuToEn(s)
}

var reCommaNum = regexp.MustCompile(`(\d),(\d)`)

func trUnitText(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	out := reCommaNum.ReplaceAllString(s, "$1.$2")
	repl := strings.NewReplacer(
		" мкг", " mcg",
		" мг", " mg",
		" МЕ", " IU",
		" ЕД", " U",
		" таб.", " tabs",
		" капс.", " caps",
		" амп.", " amps",
		" фл.", " vials",
		" пач.", " packs",
		" саше", " sachets",
		" шт.", " pcs",
		" дн.", " d.",
		" сут", " d",
		" лет", " yrs",
		" из ", " of ",
		" уд/мин", " bpm",
		" мм рт. ст.", " mmHg",
		" ммоль/л", " mmol/L",
		" мкмоль/л", " umol/L",
		" г/л", " g/L",
		" в мин", "/min",
		" кг", " kg",
		" мс", " ms",
		" шаг", " steps",
		" ккал", " kcal",
		" км", " km",
		" этаж", " fl.",
	)
	return repl.Replace(out)
}

var relationEnMap = map[string]string{
	"глава семьи": "family head",
	"отец":        "father",
	"мать":        "mother",
	"бабушка":     "grandmother",
	"дедушка":     "grandfather",
	"жена":        "wife",
	"супруга":     "wife",
	"муж":         "husband",
	"супруг":      "husband",
	"сын":         "son",
	"дочь":        "daughter",
	"брат":        "brother",
	"сестра":      "sister",
	"ребенок":     "child",
	"родственник": "relative",
}

func trRelation(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	if v, ok := relationEnMap[strings.ToLower(s)]; ok {
		return v
	}
	return translitRuToEn(s)
}

func trNameAndRelation(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	if strings.EqualFold(s, "для всей семьи") {
		return "for whole family"
	}
	if i := strings.LastIndex(s, " ("); i > 0 && strings.HasSuffix(s, ")") {
		name := translitRuToEn(s[:i])
		rel := trRelation(s[i+2:len(s)-1], lang)
		return fmt.Sprintf("%s (%s)", name, rel)
	}
	return translitRuToEn(s)
}

func trPharmacy(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	r := strings.NewReplacer(
		"Белфармация, аптека №", "Belpharmatsiya, Pharmacy #",
		"Белфармация", "Belpharmatsiya",
		"Планета здоровья", "Planeta Zdorovya",
		"г. Минск, ", "Minsk, ",
		"г. Минск", "Minsk",
		"г. ", "",
		"ул. ", "st. ",
		"пр-т ", "ave. ",
		"пр. ", "ave. ",
		"пер. ", "ln. ",
		"д. ", "bldg. ",
		"кв. ", "apt. ",
		"Аптека ", "Pharmacy ",
		"аптека №", "Pharmacy #",
	)
	return translitRuToEn(r.Replace(s))
}

var icd10EnMap = map[string]string{
	"I10":   "Essential (primary) hypertension",
	"I11.9": "Hypertensive heart disease without heart failure",
	"I20.8": "Other forms of angina pectoris (stable exertional angina)",
	"I25.1": "Atherosclerotic heart disease",
	"I48.9": "Atrial fibrillation and atrial flutter, unspecified",
	"I49.9": "Cardiac arrhythmia, unspecified",
	"I50.0": "Congestive heart failure",
	"E03.9": "Hypothyroidism, unspecified",
	"E11.9": "Type 2 diabetes mellitus without complications",
	"E66.0": "Obesity due to excess calories",
	"E78.0": "Pure hypercholesterolemia",
	"D50.9": "Iron deficiency anemia, unspecified",
	"J06.9": "Acute upper respiratory infection, unspecified",
	"J44.9": "Chronic obstructive pulmonary disease, unspecified",
	"J45.9": "Asthma, unspecified",
	"K29.5": "Chronic gastritis, unspecified",
	"M42.1": "Adult osteochondrosis of spine",
	"G47.3": "Sleep apnea",
	"N18.3": "Chronic kidney disease, stage 3",
	"Z00.0": "General medical examination",
	"Z86.7": "Personal history of diseases of the circulatory system",
}

var phraseEnMap = map[string]string{
	"Артериальная гипертензия II ст.":                                "Arterial hypertension stage II",
	"Стенокардия напряжения, ФК II":                                  "Exertional angina, FC II",
	"Целевой HbA1c < 7,5 %":                                          "Target HbA1c < 7.5%",
	"Постоянная форма, антикоагулянт":                                "Permanent form, anticoagulant",
	"Аллергия на пенициллин":                                         "Penicillin allergy",
	"Живет одна; плохо слышит — звонить громко, лучше видеозвонком":  "Lives alone; hard of hearing — call loudly, video call preferred",
	"бланк лаборатории «Синэво»":                                     "Synevo lab report",
}

func trNote(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	if v, ok := phraseEnMap[s]; ok {
		return v
	}
	if hasCyrillic(s) {
		return translitRuToEn(s)
	}
	return s
}

var vitalEnMap = map[string]string{
	"Пульс":                         "Pulse",
	"Сатурация SpO2":                "SpO2 saturation",
	"Давление систолическое":        "Systolic pressure",
	"Давление диастолическое":       "Diastolic pressure",
	"Глюкоза крови":                 "Blood glucose",
	"Температура тела":              "Body temperature",
	"Масса тела":                    "Body weight",
	"Частота дыхания":               "Respiratory rate",
	"Вариабельность пульса (RMSSD)": "Heart rate variability (RMSSD)",
	"Температура кожи":              "Skin temperature",
	"Шаги за сутки":                 "Steps per day",
	"Энергозатраты за сутки":        "Calories per day",
	"Пройдено за сутки":             "Distance per day",
	"Этажей за сутки":               "Floors per day",
	"Гликированный гемоглобин":      "Glycated hemoglobin",
	"Холестерин общий":              "Total cholesterol",
	"Холестерин ЛПНП":               "LDL cholesterol",
	"Гемоглобин":                    "Hemoglobin",
	"Креатинин":                     "Creatinine",
}

func trVital(s, lang string) string {
	if lang != "en" || s == "" {
		return s
	}
	out := s
	for ru, en := range vitalEnMap {
		if strings.Contains(out, ru) {
			out = strings.ReplaceAll(out, ru, en)
		}
	}
	out = trUnitText(out, lang)
	if hasCyrillic(out) {
		return translitRuToEn(out)
	}
	return out
}

var (
	reOutNorm = regexp.MustCompile(`^(.+?)\s+([0-9.,]+)\s*(.*?)\s*вне нормы\s*\[([^\]]+)\](.*)$`)
	reSpo2Low = regexp.MustCompile(`^SpO2\s+([0-9.,]+)%\s+ниже нормы\s*\(([^)]+)\)(.*)$`)
	reMissed  = regexp.MustCompile(`^Пропущено приемов препарата «([^»]+)» за (\d+) суток:\s*(\d+)$`)
)

func trAlertMsg(msg, lang string) string {
	if lang != "en" || msg == "" {
		return msg
	}
	if m := reOutNorm.FindStringSubmatch(msg); m != nil {
		metric := trVital(strings.TrimSpace(m[1]), "en")
		val := strings.TrimSpace(m[2])
		unit := trUnitText(" "+strings.TrimSpace(m[3]), "en")
		bounds := m[4]
		tail := strings.NewReplacer(
			" (медицинский прибор)", " (medical device)",
			" (дневник)", " (diary)",
			" (часы)", " (watch)",
		).Replace(m[5])
		if strings.TrimSpace(unit) != "" {
			return fmt.Sprintf("%s %s%s outside norm [%s]%s", metric, val, unit, bounds, tail)
		}
		return fmt.Sprintf("%s %s outside norm [%s]%s", metric, val, bounds, tail)
	}
	if m := reSpo2Low.FindStringSubmatch(msg); m != nil {
		return fmt.Sprintf("SpO2 %s%% below norm (%s)%s", m[1], m[2], m[3])
	}
	if m := reMissed.FindStringSubmatch(msg); m != nil {
		drug := trDrug(m[1], "en")
		return fmt.Sprintf("Missed doses of \"%s\" in %s days: %s", drug, m[2], m[3])
	}
	if strings.Contains(msg, "Нажата кнопка «Мне плохо»") {
		if _, after, ok := strings.Cut(msg, ":"); ok && strings.TrimSpace(after) != "" {
			return "Pressed «I feel unwell» button (SOS): " + trNote(strings.TrimSpace(after), "en")
		}
		return "Pressed «I feel unwell» button (SOS)"
	}
	if hasCyrillic(msg) {
		return trVital(msg, "en")
	}
	return msg
}
