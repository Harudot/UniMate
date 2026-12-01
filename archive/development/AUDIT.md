# UniMate V2 · Phase 1 — V1 техникийн аудит

**Огноо:** 2026-11-27, Asia/Ulaanbaatar. **Хамрах хүрээ:** локал, нэг оюутны V1 CLI, Ollama, SQLite, Docker Compose болон V2-т шилжих суурь. Энэ нь release тэмдэглэгээг хуулсан үнэлгээ биш. Код уншсан, тест ажиллуулсан, өөр өгөгдөлтэй түр сан дээр алдааг шалгасан, host DB дээр зөвхөн унших integrity шалгалт хийсэн. Энэ phase-д засвар, migration хийгээгүй.

**Дүгнэлт.** V1 нь жижиг corpus, нэг оюутны хэвийн хүсэлтэд ажилладаг. V2-ийн автомат төлөвлөлтөд шууд найдахад хоёр чухал хязгаар байна. Agent үлдсэн ажлыг гүйцэтгэлгүйгээр хэвийн үр дүн буцааж чаддаг. Мөн нэр, аргумент нь хүчинтэй tool call оюутны хүссэн *үйлдэл* мөн эсэхийг бичилтийн өмнө бие даан баталгаажуулдаггүй. Эхнийхийг fixture-тэй туршилтаар баталсан. Хоёр дахь нь source review-ээр тогтоосон хамгаалалтын цоорхой бөгөөд бодит халдлага ажиглагдаагүй.

## Арга ба нотолгооны түвшин

- **PASS/FAIL** нь энэ аудитын ажиглалт. **Static** нь кодоор тогтоосон шинж, **эрсдэл** нь тохиолдож болох үр дагавар, **өмнөх нотолгоо** нь V1 үеийн бодит transcript. Тус бүрийг ялгаж үнэлэв.
- **CRITICAL** — бодит өргөн хүрээний алдагдал эсвэл эвдрэл; **HIGH** — үндсэн зорилго, бичилтийн зөвшөөрөл, өгөгдлийн найдвартай байдалд нөлөөлнө; **MEDIUM** — тодорхой workflow буруу ажиллах эсвэл өсөлтийн бодит эрсдэл; **LOW** — оношилгоо, давтагдах байдал, хязгаарлагдмал нөлөө; **OPTIONAL** — хэрэгцээгээр сонгох сайжруулалт. Шалгасан хүрээнд CRITICAL илрээгүй. Энэ нь security certification биш.
- `git status --short --branch` exit 128. Энд болон эцэг хавтсанд Git repository байхгүй. Commit, branch, uncommitted diff, түүхэн зохиогч эсвэл V1 tag-ийг тогтоох боломжгүй. `.gitignore:1` ба `.dockerignore:1` байгаа.
- Git commit-ийн оронд **24 файлын SHA-256 snapshot** авсан: `2850f3090d825b31df893021059072c5e007b1b0505a880aa600801a14726ced`. Хамрах файл нь `task.py`, `Dockerfile`, `compose.yaml`, хоёр ignore файл, `unimate/*.py`, `tests/*.py`, `knowledge/**/*.md`, `examples/*`. POSIX relative path-аар өсөхөөр эрэмбэлж, файл бүрийн UTF-8 path + NUL byte + SHA-256 digest-ийн 32 raw byte-ыг дараалан SHA-256-д өгсөн. Хувийн өгөгдөл, .venv, generated cache, явцын баримтууд snapshot-д орохгүй.

## Одоогийн архитектур ба Architecture A

`unimate/__main__.py:18` нь English CLI ба dependency wiring; `unimate/agent.py:29` нь нэг agent; `unimate/skills.py:19` нь зургаан skill-д зориулсан tool registry; `unimate/runtime.py:44` нь Ollama HTTP adapter. `unimate/store.py:21` нь task state, `unimate/knowledge.py:35` нь RAG index, `unimate/attachments.py:33` нь хэрэглэгчийн сонгосон файл хариуцна. `knowledge/{python,java}/` нь эх материал, `examples/` нь demo, `tests/` нь offline ба live багц. `task.py:4` бол хуучин жишээ; `__main__.py:48`-д seed хийхэд илээр ашигладаг. PostgreSQL, тусдаа vector service, LangChain, Web UI шаардах техникийн нотолгоо энэ хэмжээнд гараагүй.

**Эх баримт.** Repository дотор багшийн лекцийн анхны slide/deck эсвэл албан ёсны specification байхгүй. Харин хэрэглэгчийн өмнө өгсөн `Screenshot 2026-11-26 171855.png`-ийг Downloads-оос нээж үзсэн (273144 byte, SHA-256 `f7f32ff3cfdde7902fe3bb06ae9f5a9466b083c4910184752208dd8b6c1e924d`). Хэрэглэгч үүнийг лекцийн Architecture A гэж баталсан, `PROJECT.md:18`. Доорх дүгнэлт зураг дээр харагдах найман алхмыг хамарна. Лекцийн бусад тайлбар, grading rubric-ийг бие даан шалгах эх материал байхгүй.

| Диаграмын алхам | V1 код ба үнэлгээ |
|---|---|
| 1. User Request | `__main__.py:78`, `agent.py:56`. Оролтыг хүлээж, хоосон болон 1800 тэмдэгтээс уртыг шалгана. |
| 2–4. Understand Goal → Create Plan → Select Tool | `agent.py:63`, `:82`, `skills.py:33`. Нэг Qwen дуудлага нь зорилгыг тайлбарлаж дараагийн tool call-уудыг гаргана. Тусдаа inspect хийх plan эсвэл бүрэн дуусах нөхцөлийн объект байхгүй. Зураг заавал тусдаа model шаардаагүй. |
| 5. Execute Tool | `agent.py:92`, `:111`, `skills.py:79`. Зөвшөөрсөн нэр, required fields, төрөл, зарим domain утгыг Python шалгаж гүйцэтгэнэ. |
| 6. Check Result | `agent.py:112`, `:118`, `:125`. Typed Python үр дүнг форматлаж observation болгож явуулна; зарим алдаанд өмнөх success-ийг харуулдаг. Үр дүн анхны бүх зорилгыг хангасан эсэхийг тусдаа verifier шалгахгүй. |
| 7. More Action Needed? | `agent.py:101`, `:119`. Tool ажиллахаас **өмнө** model-ийн сонгосон `continue_plan` дараагийн тойргийг зөвшөөрнө. Дахин plan хийх үед observation ордог. Дөрвөн action, ижил call давтах хязгаар бий (`:13`, `:88`, `:104`). |
| 8. Final Result | `agent.py:123`, `:132`. Өмнөх үр дүнг нэгтгэн CLI-д өгнө. Happy path диаграмтай нийцнэ; семантик бүрэн гүйцэтгэлийн хязгаар B1-д бий. |

Энэ хэсэгт богиноор бичсэн `agent.py`, `skills.py`, `__main__.py` болон доорх module нэрүүд бүгд `unimate/` дотор байрлана.

## Зургаан skill ба шалгасан зан төлөв

| Skill | Бодит хэрэгжилт ба нотолгоо | Хязгаар |
|---|---|---|
| Daily Task Management | `skills.py:20`, `store.py:41`, `:59`, `:75`. Add/list/move/complete, ID, төлөвлөсөн өдөр, deadline, restart. Offline persistence болон live CLI урсгалыг шалгав. | Calendar capacity, time slot, давхцал шийдэх scheduler байхгүй. Relative date-ийг үндсэндээ model тайлбарлаж, Python ISO огноог баталгаажуулдаг. |
| Self-Education | `skills.py:107`, `:110`. Хэлээр шүүсэн evidence + Qwen тайлбар, дасгал, хүлээх үр дүн. Python list-ийн live жишээ. | Student answer хадгалах, deterministic оноо, mastery хэмжилт байхгүй. |
| Information Assistant | `knowledge.py:73`, `skills.py:109`. Java array-ийн length асуултыг reference passage-аар хариулна. | Sources consulted жагсаалт нь өгүүлбэр бүрийн нотолгоо биш. Онлайн эх сурвалжийн шинэчлэл/URL validity шалгадаггүй. |
| Document Assistant | `attachments.py:33`, `skills.py:91`. TXT/MD/PDF, зөвхөн сонгосон attachment, excerpt label, coverage. Offline PDF нь бодит executable ашигласан, live demo нь MD. | 4 хүртэл passage. Урт баримтын бүх агуулгын дүгнэлтийг батлахгүй. OCR байхгүй. |
| Data Analysis Assistant | `attachments.py:56`, `:88`, `:94`. CSV header/өргөн шалгалт, finite numeric count, missing, nonnumeric, min/max/mean. Sample mean = 30 гэсэн test oracle бий. | Float precision, numeric хэмжигдэхүүний нэгж, missing-value policy нь хэрэглээтэй тохирох эсэхийг хүн шийднэ. Deep statistical analysis байхгүй. |
| Career and Skill Development | `skills.py:103`, `:111`. Өгсөн goal, цагийн төсөв, хичээлийн материалаас зөвлөмж гаргана. | Зөвлөмж нь суралцсан үр дүн биш. Бодит өмнөх assessment/history дээр суурилсан урт хугацааны personalisation V1-д байхгүй. |

**Tool contract.** 10 schema (task 4, бусад таван skill тус бүр 1, `clarify` 1). `skills.py:33` JSON schema-д enum, required, additionalProperties заадаг; `:48` runtime-д үл мэдэгдэх key, хоосон/хэт урт текст, integer төрлийг шалгана. Огноо, ID, status-ийн зарим дүрэм `store.py:9`, `:64`, `:75` руу хуваарилагдсан. Direct CLI `__main__.py:65` нь local operator entry point бөгөөд agent-ийн conversational identity check-ийг ашигладаггүй.

## Батлагдсан доголдол ба хэрэглэгчид үзүүлэх нөлөө

Нэмэлт функциональ кейсүүдийг `TemporaryDirectory`-ийн SQLite болон `tests/test_app.py:24`-ийн FakeRuntime ашиглан ажиллуулсан. Fixture нь model яг ийм хариу өгөх давтамжийг хэмжихгүй; Python controller ийм хариунд юу хийхийг давтагдахаар тогтооно.

| ID / зэрэг | Нөхцөл, хүлээсэн ба ажигласан үр дүн | Засварын чиглэл |
|---|---|---|
| B1 **HIGH** | Түр DB-д “Review chapter” ажлыг 2026-12-07-д нэмээд 2026-12-11 рүү зөөх хүсэлт өгсөн. Эхний fixture call ажил хадгалж `continue_plan=true` өгсөн. Дараагийн assistant message тексттэй, tool call-гүй. Хүлээсэн нь үлдсэн алхмыг биелүүлэх эсвэл дутууг тайлагнах. Бодит нь хоёр model call-ийн дараа зөвхөн 12-07-ны мөр, зөөж чадаагүй тухай тайлбаргүй. `agent.py:83–87,123–133`. | Бүх хүссэн action гүйцсэн, тодруулга шаардлагатай, эсвэл partial гэдгийг ялгах төгсгөлийн төлөв. |
| B2 **MEDIUM** | Нэг request key-тэй хоёр өөр title өгсөн. Хоёр дахь нь conflict мэдэгдэхийн оронд эхний title/ID-г буцаасан, DB-д нэг мөр. `store.py:46–53`, `__main__.py:69–73`. Ижил payload-тай retry зөв ажилладгийг existing test шалгадаг. | Анхны normalized creation parameters-ийг key-тэй холбоод өөр payload-д conflict буцаах. Одоогийн зассан task state-ийг анхны payload гэж үзэхгүй. |
| B3 **MEDIUM** | Хүчинтэй `alpha.md`-ийн дараа олдохгүй файл attach хийхэд CLI алдаа хэлсэн ч одоогийн attachment `alpha.md` хэвээр. CLI-г ажиллуулж probe зөвхөн идэвхтэй файлын нэрийг уншсан. Дараагийн “энэ баримт”-ын хариу буруу материалд үндэслэх эрсдэлтэй. `__main__.py:84–92`. | Идэвхтэй файлыг тодорхой мэдээлэх эсвэл шинэ сонголт бүтэлгүйтвэл attachment-ийг цэвэрлэх. |
| B4 **LOW** | “Teach me to store a ruby in a Python dictionary.” гэдэг Python асуултыг scope guard татгалзсан; model calls = 0. `skills.py:9–16,104–105`, `agent.py:59`. | Language нэрийн утгыг өгүүлбэр дэх зорилготой тулгах. Python эерэг кейс, бодитоор хамааралгүй хэлний сөрөг кейсийг хослуулж шалгах. |
| B5 **LOW** | Байхгүй task-ийн хүсэлтэд `UniMateError` гарч, тухайн хүсэлт interaction history-д бичигдээгүй (history length = 0). Дараагийн “I meant …” тодруулгад өмнөх алдаа/зорилго үгүй. `agent.py:125–133`. | Сэргээж болох алдаанд богино structured context хадгалах. |

## Security, өгөгдлийн бүрэн бүтэн байдал, эрсдэл

Нэг хэрэглэгчийн локал threat model хэрэглэв. Энд source review ба энгийн QA хийсэн. Adversarial prompt-аар tool ашиглуулах, data disclosure, код ажиллуулах халдлагын туршилт хийгээгүй.

| ID / зэрэг | Нотолгоо, одоогийн хамгаалалт, үлдсэн эрсдэл |
|---|---|
| S1 **HIGH** · static control gap | Planner-д хэрэглэгчийн хүсэлтээр л өөрчлөлт хийх заавар бий. `agent.py:67,108–111` дээр move/complete-д identity шалгадаг ч хэрэглэгч энэ төрлийн mutation хүссэн эсэхийг Python бүх write-д бие даан шалгахгүй. Task ID-г таних нь үйлдэл хийх эрхийн нотолгоо биш. Allowlist нь боломжит үйлдлийг хязгаарлана. Write intent ба operand-ийг одоогийн хүсэлттэй холбох хяналтыг нэмэх. Буруу бичилт бодит model-оор амжилттай хийсэн гэж дүгнээгүй. |
| S2 **MEDIUM** · prompt injection эрсдэл | `skills.py:70–76` нь баримтыг JSON evidence болгож, instruction гэж үзэхгүй байхыг model-д хэлдэг. Энгийн document fixture дээр generation-д tools=None байсныг шалгав. Гэхдээ filename planner-ийн system context-д (`agent.py:62,71`), үүсгэсэн текст observation болон дараагийн conversation-д ордог (`:75,118`). Prompt заавар дангаараа итгэлцлийн заагийг батлахгүй. Untrusted metadata/result-ийг тэмдэглэх, state-changing tool-ийг програмын түвшинд хамгаалах. |
| S3 **MEDIUM** · privacy | Default Ollama loopback, SQL-д bound parameters (`runtime.py:33`, `store.py:47,72,80`), model-д filesystem/shell tool өгөөгүй. Operator `OLLAMA_URL`-ийг өөрчилбөл асуулт, баримтын excerpt, history тэр endpoint руу дамжина. SQLite, volume нэг локал хэрэглэгчид зориулагдсан. Multi-tenant access, encryption, retention/deletion policy нотлогдоогүй. V2-д үнэлгээ хадгалахаас өмнө data boundary-г тодорхойлох. |
| S4 **MEDIUM** · resource | Файлд 2 MB, текстэд 250k тэмдэгт, PDF-д 20s timeout бий. PDF stdout нь эхлээд бүхэлдээ буферлэгдэж, дараа нь текстийн хязгаар шалгадаг (`attachments.py:35–52`). Бодит peak memory, нягтарсан том PDF хэмжээгүй. Ingestion нь бүх өөрчлөгдсөн passage/vector-ийг commit хүртэл цуглуулдаг (`knowledge.py:47,62`). |
| S5 **LOW** · deployment | `Dockerfile:1–10` non-root user, `compose.yaml:12` named volume, нийтэд publish хийсэн port байхгүй. Base image tag болон apt packages digest/version-оор тогтоогүй. Энэ удаа image SBOM, dependency CVE, host ACL эсвэл network exposure-ийн тусгай аудит хийгээгүй. |

**SQLite.** `store.py:24–39` нь transaction, request_id UNIQUE, date index, documents→chunks FK cascade-тэй. Host-ийн `.unimate/unimate.sqlite3`-г `mode=ro`-оор шалгав: 106496 byte, 2 task, 6 document, 6 chunk, chunk бүр 2560 float32, `quick_check=ok`, `foreign_key_check` 0 мөр, `user_version=0`. Query plan нь огноонд `tasks_by_date` ашигласан. Хэрэглэгчийн task-ийн текстийг тайланд аваагүй. Энэ нь host snapshot; Docker volume-ийн байдал тусдаа.

**D1 HIGH · V2 шаардлагын зөрүү.** `AGENTS.md:59`-д заасан goals, assessment, суралцсан үйл явдал, батлагдсан ахицад зориулсан entity байхгүй. Tasks, documents, chunks гурав л байна. `agent.py:32–39,74–75` нь 3 харилцааг RAM-д хадгалж текстийг 700/950 тэмдэгтээр тасална. Restart ба /clear үед conversation алга болно. Career/teach нь skill хооронд дамжих баталгаатай learner record ашигладаггүй. Энэ бол хүлээгдэж буй V2 ажил. V1-ийн амжилттай demo үүнийг батлахгүй.

**D2 MEDIUM · migration ба concurrency.** `store.py:27–39`-ийн CREATE IF NOT EXISTS нь schema migration биш. Status, date-д DB-level CHECK алга. `knowledge.py:45–69` embedding үеийн алдаанд хуучин index-ээ хадгалдаг ч source snapshot-ийг transaction-оос өмнө авдаг. Давхацсан хоёр ingest эсвэл тасарсан upgrade дээр reconciliation/restore шалгагдаагүй. V1 хэрэглэгчийн data дээр migration туршаагүй.

**D3 MEDIUM · RAG ба confidence.** Зургаан богино note: Python lists, dictionaries, functions; Java arrays, collections, exceptions (`knowledge/python/lists.md:1`, `knowledge/java/arrays.md:1` ба ижил хавтасны notes). Үг/paragraph-аар 1000 тэмдэгтэд тасалж, найм хүртэл passage-ийг batch-аар embed хийнэ (`knowledge.py:12,59`). Хэл болон model tag-аар шүүж normalized vector-ийн cosine + lexical overlap-аар эрэмбэлээд 3 хүртэл хэсэг өгнө (`:73–96`). Хэл бүрт гуравхан chunk байгаа тул default top-3 нь уг хэлний бүх материалыг буцаана. Хамаарал бага үед босгоор татгалзах, claim бүрийг source-той тулгах хяналт байхгүй. 4/4 top-1 нь тухайн дөрвөн асуултын хэмжүүр.

**D4 MEDIUM · алдаа ба logging.** HTTP timeout/error-ийг хэрэглэгчийн түвшинд хөрвүүлнэ (`runtime.py:44–57`), олон алхамт `UniMateError`-т partial үр дүн өгнө. Гэвч `agent.py:125` нь SQLite зэрэг бусад алдааг өөрөө барихгүй. Өмнө commit болсон action-ийн тухай мэдээлэл гаднах CLI exception handler хүрэхдээ алдагдаж болзошгүй (`__main__.py:91–96`). `agent.py:110`-д tool name INFO log бий. Дуудлагын хугацаа, outcome, correlation ID, DB contention metrics байхгүй. Sensitive текстийг log болгохгүйгээр telemetry нэмэх боломжтой.

**D5 LOW · давтагдах байдал.** Commit/release tag байхгүй, model tag, Python base image өөрчлөгдөж болно. `tests/live_demo.py:53–57` нь ихэвчлэн substring болон source path шалгадаг; Python `-O` нь түүний assert-уудыг арилгана. Хэвийн Python-оор ажиллуулсан. Тухайн Windows PDF test нь Git for Windows дахь Glyph & Cog `pdftotext 4.00` ашиглав. Dockerfile нь Poppler суулахаар заасан. Хоёр binary-ийн PDF compatibility ижил гэдгийг энэ тест нотлохгүй.

## Ажиллуулсан тест ба performance baseline

**Орчин.** Windows build 26200, AMD64, 12 logical CPU, host Python 3.11.0 / SQLite 3.38.4, мөн Python 3.14.2. Ollama 0.40.18, chat model ID `d8b0f5e9760c` (3.3 GB), embedding ID `df5bd2e3c74c` (2.5 GB). `ollama ps`-ийн нэг агшинд chat model 3.7 GB, CPU/GPU 50%/50%, context 4096 байсан. Энэ нь нийт системийн peak RAM/VRAM хэмжилт биш. `runtime.py:65–71`-ийн temperature 0, num_predict 500, think/stream false. Docker client 29.9.2, Compose v5.6.1.

| Шалгалт | Бодит үр дүн |
|---|---|
| PASS · offline | `python -m unittest discover -v` — Python 3.11.0 дээр 14/14, 1.133 s, failed 0, skipped 0. Project venv 3.11.0 дээр мөн 14/14, 2.611 s. Python 3.14.2 дээр 14/14, 1.349 s. `tests/test_app.py:58,86,120,140,166,182,218`. Эдгээр нь нэг suite-ийн давтан ажиллуулалт. |
| PASS · live integration | `python -m unimate doctor` хоёр model олсон. `python -u -m tests.live_demo` exit 0, **233.871 s wall time**, нэг run. Fresh temp SQLite-д 6/6 document index хийсэн. Дөрвөн top-1 oracle 4/4. Арван хүсэлт 10/10: task-ийн 4 үйлдэл, information, teach, career, document, CSV, scope татгалзалт. Тусдаа CLI process persisted DB-г нээж unfinished=0 гэдгийг шалгасан. 10-ын доторх scope кейс deterministic guard-аар дуусдаг. `tests/live_demo.py:17,26,36,53,60`. |
| PASS · жинхэнэ replan | Шинэ түр DB-д “Add a task titled Lab notes for 2026-12-05, then mark it complete.” Эхний chat-д 0 observation, `add_task` (19.279 s). Дараагийн chat-д 1 observation, `complete_task` (5.108 s). Эцэст нэг л мөр, ижил ID, completed. B1-тэй хамтатгавал success ба partial хоёр зам ялгарна. |
| PASS · нэмэлт retrieval | Host index-ийг read-only нээсэн. “Which collection grows when I append more course names?” → `java/collections.md#1` (8.049 s); “What value comes back if my function ends without a return?” → `python/functions.md#1` (0.403 s). Эдгээр хоёр асуулт үндсэн дөрвөн oracle-д ороогүй. |
| Ажиглалт · хамрахгүй сэдэв | “How do asyncio TaskGroup cancellation semantics work?” → 3 passage, эхнийх `python/functions.md#1` (0.271 s). Материалд TaskGroup байхгүй. Энэ нь retrieval түвшний ажиглалт; эцсийн LLM хариу зохиосон гэж дүгнээгүй. Дараалсан гурван timing нь model residency/load ялгаатай байж болох n=1 үзүүлэлтүүд. |
| PASS · локал DB ба Compose | Read-only DB шалгалтууд дээрх үр дүнтэй. `docker compose config --quiet` exit 0. Аудитын турш application/deployment/test/corpus fingerprint болон host SQLite файлын SHA-256 ижил байсан. |
| BLOCKED · шинэ Docker run | Энэ session-д Docker server-ийн named pipe олдсонгүй. Шинэ build, container doctor/chat эсвэл volume-ийн live integrity шалгаагүй. V1 үед хэрэглэгчийн тусдаа CMD transcript-д image build, doctor, 6 document ingest, seed, тусдаа chat container-аас хадгалсан task уншсан бодит нотолгоо бий (`PROGRESS.md:11–12`). |
| FAIL · нэмэлт хүлээлт | Дутуу ажиллагааг мэдэгдэх, request key conflict-ийг илрүүлэх, attachment солилтын үлдсэн төлөвийг ил тод болгох, зөв сэдвийг хүлээн авах, сэргээх context хадгалах кейсүүд B1–B5-д ажиглагдсан. Албан ёсны 14 тестийн failure count-д эдгээр тусгай шалгалт ороогүй. |

**Дотоод үйлдлийн хугацаа.** Нэг warm-up хийсний дараа wall-clock `perf_counter`. p95 = эрэмбэлсэн sample-ийн nearest-rank. Live demo ажиллаж байх үед авсан локал хэмжилт тул SLA эсвэл тусгаарласан hardware benchmark гэж хэрэглэхгүй.

| Ажил | N | Median | p95 |
|---|---:|---:|---:|
| SQLite, 500 synthetic task-аас огноонд тохирох 50 мөр унших | 100 | 0.132 ms | 0.300 ms |
| Нэг numeric баганатай 1000 мөрийн CSV-г задлан aggregate хийх | 100 | 0.853 ms | 1.979 ms |
| Шинэ Python subprocess-д CLI асаах, /clear, /quit | 10 | 320.885 ms | 364.535 ms |

Retrieval нь сонгосон хэлний бүх мөрийг `fetchall` хийж, бүх vector-ийг Python-д задлан dot product хийж, дараа нь эрэмбэлдэг. N passage, D dimension бол тооцоо O(ND + N log N), унших vector өгөгдөл O(ND). Одоогийн зургаан passage-аар том corpus-ийн throughput, concurrent p95, peak RSS, token/sec, cold start-ийг тусад нь дүгнэх боломжгүй. CSV нь тоон утгуудыг санах ойд цуглуулдаг (`attachments.py:67,91`).

### Давтах дараалал

Repository root-оос дараах PowerShell командуудыг ажиллуулна. Offline болон live suite өөрийн temp directory ашиглана. Оюутны DB-г seed хийх буюу дахин индексжүүлэх шаардлагагүй. Ижил model ID ашиглаж, optimizer flag-гүй ажиллуулна.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python --version
ollama --version
ollama list
python -m unimate doctor
python -m unittest discover -v
Measure-Command { python -u -m tests.live_demo | Out-Host }
$LASTEXITCODE
docker compose config --quiet
```

Доорх Python snippet-ийг repo root-оос ажиллуулбал microbenchmark-ийн workload, warm-up, percentile арга ижил байна.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from statistics import median
from math import ceil
import os, sys, subprocess
from unimate.store import Store
from unimate.attachments import Attachment, analyze_csv

def bench(label, n, fn):
    fn()
    times = []
    for _ in range(n):
        start = perf_counter()
        fn()
        times.append(1000 * (perf_counter()-start))
    print(label, n, round(median(times),3), round(sorted(times)[ceil(.95*n)-1],3))

with TemporaryDirectory() as tmp:
    db = Store(Path(tmp))
    try:
        for i in range(500):
            db.add(f"Study {i}", f"2026-11-{1+i%10:02d}")
        csv = Attachment("study.csv","minutes\n"+"30\n"*1000,"csv")
        bench("sqlite_50_of_500",100,lambda:db.list("2026-11-01"))
        bench("csv_1000",100,lambda:analyze_csv(csv,"minutes"))
        env = {**os.environ, "UNIMATE_DATA":tmp,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1"}
        bench("cli_start_clear_exit",10,lambda:subprocess.run([sys.executable,"-m","unimate","chat"],input="/clear\n/quit\n",text=True,capture_output=True,check=True,env=env))
    finally:
        db.db.close()
```

## Хараахан шалгаагүй зүйл ба сайжруулалтын дараалал

Албан ёсны live suite нь instruction мөрдөх чанарыг бүрэн үнэлдэггүй. Урт тасалдсан яриа, суралцагчийн алдаанд өгсөн саналын зөв байдал, ишлэл өгүүлбэрээ дэмжиж байгаа эсэх, тогтмол бус model хариултын давтамж, олон process-ийн ingest/write, power failure, backup restore, adversarial input, том PDF/corpus, өөр GPU болон шинэ Docker build дээрх test нь **хэмжигдээгүй**. Энэ audit дотор V2 personalization, migration эсвэл security засвар хэрэгжүүлээгүй.

| Дараалал | Зэрэг | Ажил ба хүлээн авах шалгуур |
|---|---|---|
| 1 | HIGH | B1, S1. Бичих үйлдэл, зорилтот entity, дууссан/үлдсэн алхмыг controller түвшинд холбох. Read-only хүсэлт state өөрчлөхгүй, хоёр дахь алхам гүйцээгүй бол UI partial гэж хэлдэг regression test-тэй болох. |
| 2 | HIGH | D1–D2. Goal, assessment attempt, study event, progress-ийн өгөгдлийн утга, retention, migration хувилбарыг тогтоох. Шинэ schema-г populated V1 хуулбар дээр туршиж task ID, status, deadline, index integrity хадгалагдсан ба бодит score restart-ын дараа сэргэсэн гэдгийг шалгах. |
| 3 | MEDIUM | B2–B3, S2–S4, D4. Key/payload зөрчил, failed attachment switch, DB contention/partial commit, feedback дахь untrusted контент, PDF-ийн хэмжээний хязгаарт regression coverage нэмэх. |
| 4 | MEDIUM | D3. Сэдвийн coverage болон evaluation-ийг өргөжүүлэх. Хамрахгүй асуулт, төөрөгдүүлэм ойролцоо passage, ишлэл, дасгалын expected outcome-г бие даасан oracle-аар шалгах. Том corpus-д чанар ба хугацааг хамтад нь хэмжсэний дараа index сонгох. |
| 5 | LOW | B4–B5, D5. Scope ба тодруулгын UX, machine-readable outcome/timing, release fingerprint, dependency/version болон сэргээх баримтыг сайжруулах. Docker-enabled орчинд энгийн smoke test-ийг давтдаг болгох. |
| 6 | OPTIONAL | Хэрэгцээ, хэмжилтээр үндэслэгдсэн үед л илүү том vector index эсвэл нэмэлт UI авч үзэх. Одоогийн эхний эрсдэлүүдийг шийдэхэд framework migration шаардлагагүй. |

**Phase 1-ийн гарц** нь энэ аудит, баталгаатай baseline ба дээрх дараалал. V1-ийн түүхэн release бүртгэл хэвээр; шинэ доголдлуудыг V2 backlog-д тусгав.
