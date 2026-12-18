from __future__ import annotations

import json
import asyncio
import tempfile
import sqlite3
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

try:
    import edge_tts
except ImportError:
    edge_tts = None

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "jiang_an_stories.db"
VOICE_MAP = {"zh": "zh-CN-XiaoxiaoNeural", "en": "en-US-AriaNeural"}

SOURCES = [
    ("s1", "武汉市人民政府 · 巴公房子复活记", "巴公房子保护修缮与城市更新", "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml"),
    ("s2", "共产党员网 · 《党史上的重要会议》八七会议", "八七会议时间、地点与历史作用", "https://www.12371.cn/2022/11/10/VIDE1668046562127759.shtml"),
    ("s3", "湖北广播电视台长江云 · 走近新晋国保文物", "宋庆龄汉口故居、汉口近代建筑群报道", "https://news.hbtv.com.cn/p/1747713.html"),
    ("s4", "长江网 · 咸安坊公开报道", "咸安坊历史街区与里分住宅信息", "http://news.cjn.cn/whpd/yw_19947/202407/t4954668.htm"),
    ("s5", "武汉市人民政府 · 武汉市概况", "武汉近代城市沿革与历史文化背景", "https://www.wuhan.gov.cn/zjwh/whgk/202004/t20200414_999422.shtml"),
    ("s6", "八七会议会址纪念馆 · 馆方官网入口", "八七会议会址纪念馆展陈与参观信息", "https://www.192787.cn/"),
    ("s7", "湖北广播电视台长江云 · 走近新晋国保文物", "宋庆龄汉口故居、汉口近代建筑群报道", "https://news.hbtv.com.cn/p/1747713.html"),
    ("s8", "中国青年网 · 武汉江岸红色场馆", "八路军武汉办事处、新四军军部旧址报道", "https://agzy.youth.cn/qsnag/zxbd/202007/t20200706_12398341.htm"),
    ("s9", "长江网 · 咸安坊公开报道", "咸安坊历史街区与里分住宅信息", "http://news.cjn.cn/whpd/yw_19947/202407/t4954668.htm"),
    ("s10", "长江网 · 巴公房子公开报道", "巴公房子建筑与街区信息", "http://news.cjn.cn/csqpd/wh_20004/202411/t5031872.htm"),
    ("s11", "携程 · 汉口东正教堂景点页", "东正教堂实景与景点公开信息", "https://you.ctrip.com/sight/wuhan145/1493195.html"),
    ("s12", "去哪儿 · 八七会议会址页面", "八七会议会址实景与游客信息", "https://touch.go.qunar.com/poi/710846"),
    ("s13", "抗日战争纪念网 · 汉口新四军军部旧址", "新四军武汉办事处旧址公开报道", "https://www.krzzjn.com/show-1042-78084.html"),
    ("s14", "新浪新闻 · 汉口美国领事馆旧址图文报道", "美国领事馆旧址实景与历史建筑信息", "https://k.sina.com.cn/article_1418100113_p54867d9102700bbsa.html"),
    ("s15", "去哪儿 · 汉口英商怡和洋行大楼页面", "怡和洋行大楼实景与建筑信息", "https://touch.travel.qunar.com/comment/10159546137"),
    ("s16", "新浪财经 · 平和打包厂旧址报道", "平和打包厂工业遗产与再利用信息", "https://cj.sina.com.cn/articles/view/2810373291/va782e4ab02002dgex"),
    ("s17", "中国共产党新闻网 · 八七会议纪念资料", "八七会议历史背景与会议内容", "https://www.12371.cn/2021/08/07/VIDE1628336880883826.shtml"),
    ("s18", "中国共产党新闻网 · 八七会议历史文献", "八七会议历史文献与党史背景", "https://cpc.people.com.cn/GB/64107/65708/65722/4445282.html"),
    ("s19", "央广网湖北 · 汉口红色建筑报道", "八七会议会址现场与江岸红色史迹", "https://www.cnr.cn/hubei/zt/hkzxmhja/hsja/gs/20210406/t20210406_525455027.shtml"),
    ("s20", "中共中央党史和文献研究院 · 《党史上的重要会议》八七会议", "八七会议党史研究资料", "https://www.dswxyjy.org.cn/n1/2022/1109/c448623-32562044.html"),
    ("s21", "武汉市人民政府 · 巴公房子报道", "巴公房子公开报道与城市更新信息", "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml"),
    ("s22", "国际在线湖北 · 江岸红色地图", "江岸区红色点位与革命旧址信息", "https://hb.cri.cn/n/20210313/4d7c23ba-80e1-f9d4-6f86-56b5a9f8b7af.html"),
    ("s23", "长江云 · 江岸宋庆龄故居活动报道", "宋庆龄汉口故居纪念馆现场信息", "https://m.hbtv.com.cn/p/1987124.html"),
    ("s24", "中国青年报 · 汉口老建筑导览", "汉口近代建筑群与历史街区背景", "https://zqb.cyol.com/html/2021-05/14/nw.D110000zgqnb_20210514_4-05.htm"),
    ("s25", "央广网 · 黎黄陂路历史街区报道", "江岸历史街区与近代建筑群背景", "https://www.cnr.cn/hubei/jcgd/20230107/t20230107_526116963.shtml"),
    ("s26", "腾讯新闻 · 百年巴公房子华丽归来", "巴公房子修缮后开放与街区现场", "https://news.qq.com/rain/a/20241206A01B3M00"),
]

MATERIAL_SOURCE_IDS = {
    "01": ["s6", "s17", "s18", "s19"],
    "02": ["s8", "s13", "s22", "s24"],
    "03": ["s7", "s23", "s24", "s25"],
    "04": ["s8", "s13", "s22", "s24"],
    "05": ["s14", "s22", "s24", "s25"],
    "06": ["s15", "s22", "s24", "s25"],
    "07": ["s11", "s22", "s24", "s25"],
    "08": ["s9", "s22", "s24", "s25"],
    "09": ["s16", "s22", "s24", "s25"],
    "10": ["s10", "s21", "s24", "s26"],
}

BUILDINGS = [
    ("01", "八七会议会址", "Site of the August 7th Meeting", "汉口鄱阳街 · 重点革命史迹", "https://youimg1.c-ctrip.com/target/100h0r000000gulggADFE_C_480_375.jpg", "s17", "1927 年 8 月 7 日，中共中央在汉口召开紧急会议。会址保留了这段中国革命史的重要现场记忆，是今天游客理解“八七会议”历史背景的核心地点。", "On August 7, 1927, the Central Committee of the Communist Party of China held an emergency meeting in Hankou. The preserved site is a key place for understanding this turning point in revolutionary history."),
    ("02", "八路军武汉办事处旧址", "Former Wuhan Office of the Eighth Route Army", "汉口长春街 · 革命旧址", "https://img1.qunarzz.com/travel/d7/1805/a5/d75796a72d3dacb5.jpg", "s8", "抗日战争时期，八路军武汉办事处承担联络、宣传和统战等工作。公开资料确认其革命旧址身份；关于室内陈设的具体年代，暂无确切资料。", "During the War of Resistance against Japan, the office handled liaison, publicity and united-front work. Public records confirm the revolutionary-site identity. Exact dates for individual interior furnishings are not confirmed."),
    ("03", "宋庆龄汉口旧居", "Soong Ching Ling’s Former Residence in Hankou", "汉口沿江大道 · 名人故居", "https://img.cjyun.org.cn/a/10008/201911/7b13842847ac59c4334b76b89cb72a38.jpeg", "s7", "这处建筑以宋庆龄在汉口的居住与活动记忆为主题。馆方公开介绍显示，故居通过建筑、文献和展陈讲述近代中国的公共历史。具体居住天数暂无确切资料。", "This residence presents Soong Ching Ling’s life and activities in Hankou. According to the museum’s public introduction, the building and its exhibits tell a story of modern China. The exact number of days she stayed here is not confirmed."),
    ("04", "汉口新四军军部旧址", "Former Headquarters of the New Fourth Army in Hankou", "汉口胜利街 · 革命旧址", "https://www.krzzjn.com/uploadfile/2018/0725/20180725055446378.jpg", "s13", "公开文物资料将其列为武汉近现代革命史迹之一。它见证了新四军在武汉时期的机构活动。关于部分房间的具体使用分工，现有公开资料没有统一说法，暂无确切资料。", "Public heritage records identify it as a modern revolutionary site in Wuhan. It witnessed the New Fourth Army’s activities in the city. The exact use of some rooms is not consistently documented."),
    ("05", "汉口美国领事馆旧址", "Former US Consulate in Hankou", "汉口洞庭街 · 近代外交建筑", "https://n.sinaimg.cn/sinacn20/0/w1920h1280/20181016/7836-hmhafis0636839.jpg", "s14", "这类领事机构建筑是汉口开埠后多国机构进入城市的实物见证。武汉市文物公开名录确认其历史建筑身份；具体建成年份在不同公开资料中有差异，本页不作单一年份判断。", "Consular buildings like this one are material evidence of the international institutions that entered Hankou after its opening as a port. Wuhan’s heritage list confirms its historical-building status. Public sources differ on the exact construction year, so no single year is asserted here."),
    ("06", "汉口英商怡和洋行大楼", "Jardine Matheson Building in Hankou", "汉口沿江大道 · 商贸建筑", "https://youimg1.c-ctrip.com/target/100s16000000z3ku6523A.jpg", "s15", "怡和洋行大楼属于汉口近代商贸建筑遗存。公开名录和历史文化街区资料支持其作为沿江近代城市景观的一部分被保护。具体哪一年完成主体结构，暂无确切资料。", "The Jardine Matheson Building is a surviving commercial building from modern Hankou. Public heritage lists and historic-district materials support its protection as part of the riverfront cityscape. The exact year its main structure was completed is not confirmed."),
    ("07", "汉口东正教堂", "Hankou Orthodox Church", "汉口鄱阳街 · 宗教建筑", "https://dimg04.c-ctrip.com/images/02Y3n120009f25ucbE818_R_1080_808_Q90.jpg", "s11", "东正教堂是汉口近代多元城市文化的建筑见证。文物公开名录确认其历史建筑价值；关于最初使用的具体教派分支，暂无确切资料。", "The Orthodox Church is architectural evidence of Hankou’s diverse modern urban culture. Public heritage lists confirm its historical value. The exact original denomination is not confirmed by the sources used here."),
    ("08", "咸安坊", "Xian’an Fang Historic Lane", "汉口胜利街 · 里分住宅", "http://news.cjn.cn/whpd/yw_19947/202407/W020240726339027945587.jpeg", "s4", "咸安坊是江岸历史文化街区中具有代表性的里分住宅。街巷尺度、连续的砖木住宅和生活痕迹，共同构成汉口近代居住文化的样本。具体首批住户名单暂无确切资料。", "Xian’an Fang is a representative lilong residential lane in Jiang’an’s historic district. Its street scale, continuous brick-and-wood homes and traces of daily life show modern Hankou’s residential culture. A complete list of its first residents is not confirmed."),
    ("09", "平和打包厂旧址", "Former Pinghe Packing Factory", "汉口青岛路 · 工业遗产", "https://n.sinaimg.cn/sinakd20220611s/722/w900h622/20220611/409c-332fe7380c6492cf5899facbeb55908b.jpg", "s16", "平和打包厂是汉口开埠后商业贸易与工业生产留下的建筑遗存。公开资料将其作为近代工业遗产进行保护与再利用。关于早期主要出口商品的精确比例，暂无确切资料。", "The Pinghe Packing Factory is a surviving building from Hankou’s modern trade and industrial history. Public materials treat it as industrial heritage for conservation and adaptive reuse. Exact proportions of early exported goods are not confirmed."),
    ("10", "巴公房子", "Bagong House", "汉口鄱阳街 · 近代住宅建筑", "http://news.cjn.cn/csqpd/wh_20004/202411/W020241111721965021097.png", "s10", "巴公房子是江岸近代居住建筑的代表性遗存。公开文物资料确认其历史建筑价值，建筑本体和街区关系比单一名人故事更能说明汉口近代生活方式。关于最初住户的完整名单，暂无确切资料。", "Bagong House is a representative surviving residence from modern Jiang’an. Public heritage materials confirm its historical value. The building and its relationship to the street tell more about modern Hankou life than a single-person legend. A complete list of its first residents is not confirmed."),
]

QUESTIONS = {
    "01": [("这里为什么叫“八七会议”？", "Why is it called the August 7th Meeting?", "会议日期是 1927 年 8 月 7 日，因此形成了今天沿用的简称。", "The name comes from the meeting date, August 7, 1927."), ("会议讨论了什么问题？", "What did the meeting discuss?", "公开史料将其与大革命失败后的形势判断和革命方针调整联系起来。", "Public historical records connect it with reassessing the situation after the failure of the revolution and adjusting revolutionary policy."), ("现在还能看到当年的房子吗？", "Can visitors still see the original building?", "会址作为革命文物旧址被保存并向公众开放，现场以文保标识和展陈为准。", "The site has been preserved as a revolutionary heritage site. Current displays and heritage signage provide the on-site details.")],
    "02": [("这里当年主要做什么？", "What did this office do?", "主要承担联络、宣传和统战等工作。", "It mainly handled liaison, publicity and united-front work."), ("和抗战有什么关系？", "How was it related to the war?", "它是抗日战争时期武汉地区开展相关工作的机构旧址。", "It was an office involved in wartime work in Wuhan."), ("室内陈设还是原来的吗？", "Are the interiors original?", "具体陈设的年代没有统一公开资料，暂无确切资料。", "The dates of individual furnishings are not consistently documented." )],
    "03": [("这处旧居主要讲谁在汉口的经历？", "Whose Hankow story does this residence present?", "公开介绍以宋庆龄在汉口的居住与活动记忆为主题。", "Public introductions present Soong Ching Ling's residence and activities in Hankow."), ("这里怎样呈现这段历史？", "How is this history presented here?", "馆方通过建筑、文献和展陈讲述近代中国的公共历史。", "The museum uses the building, documents and exhibitions to tell a public-history story of modern China."), ("宋庆龄在这里住了多久？", "How long did Soong Ching Ling stay here?", "现有公开资料没有稳定给出居住天数，暂无确切资料。", "The public sources used here do not establish the exact number of days she stayed." )],
    "04": [("这里和新四军有什么关系？", "How is this site connected to the New Fourth Army?", "公开文物资料将其列为新四军在武汉时期机构活动相关的革命旧址。", "Public heritage materials identify it as a revolutionary site connected with the New Fourth Army's activities in Wuhan."), ("这处旧址在武汉时期承担什么作用？", "What role did the site have in Wuhan?", "它见证了新四军在武汉时期的机构活动，具体部门分工暂无统一公开说法。", "It witnessed the New Fourth Army's institutional activities in Wuhan. The exact department assignments are not consistently documented."), ("每个房间的用途都能确定吗？", "Can the use of every room be confirmed?", "部分房间的具体使用分工没有统一公开资料，暂无确切资料。", "The specific use of some rooms is not consistently documented." )],
    "05": [("这座旧址反映了怎样的汉口城市背景？", "What Hankou history does this site reflect?", "领事机构建筑是汉口开埠后多国机构进入城市的实物见证。", "Consular buildings are material evidence of the international institutions that entered Hankou after it opened as a port."), ("这座建筑确切建于哪一年？", "In what year was this building built?", "不同公开资料对建成年份的表述有差异，本页不作单一年份判断。", "Public sources differ on the construction year, so this page does not assert a single year."), ("现在还是领事馆吗？", "Is it still a consulate today?", "当前用途和开放状态不在本页已核实史料范围内，请以现场公告为准。", "Its current use and access status are outside the verified historical scope here. Follow on-site notices." )],
    "06": [("怡和洋行大楼属于什么类型的建筑？", "What kind of building was the Jardine Matheson building?", "它属于汉口近代商贸建筑遗存，是沿江近代城市景观的一部分。", "It is a surviving commercial building from modern Hankou and part of the historic riverfront cityscape."), ("它为什么和沿江街区有关？", "Why is it connected to the riverfront district?", "公开名录和历史文化街区资料支持其作为沿江近代城市景观的一部分被保护。", "Public heritage lists and historic-district materials support its protection as part of the riverfront cityscape."), ("主体结构哪一年完成？", "When was its main structure completed?", "现有公开资料没有稳定确认主体结构完成年份，暂无确切资料。", "The public sources used here do not establish the exact year its main structure was completed." )],
    "07": [("东正教堂反映了怎样的城市文化？", "What urban culture does the Orthodox Church reflect?", "它是汉口近代多元城市文化的建筑见证。", "It is architectural evidence of Hankou's diverse modern urban culture."), ("它最初属于哪个具体教派分支？", "Which exact denomination originally used it?", "现有公开资料无法稳定确认最初使用的具体教派分支，暂无确切资料。", "The public sources used here do not establish the exact original denomination."), ("现在可以正常参观吗？", "Can visitors visit it now?", "当前开放状态请以景点页面和现场公告为准，本页不替代即时通知。", "Current access should follow the attraction page and on-site notices. This page does not replace live notices." )],
    "08": [("咸安坊是什么类型的街区？", "What kind of neighborhood is Xian'an Fang?", "咸安坊是江岸历史文化街区中具有代表性的里分住宅。", "Xian'an Fang is a representative lilong residential lane in Jiang'an's historic district."), ("现场看什么能理解它的居住文化？", "What should visitors look at to understand its residential culture?", "街巷尺度、连续的砖木住宅和生活痕迹，共同构成汉口近代居住文化的样本。", "Its street scale, continuous brick-and-wood homes and traces of daily life show modern Hankou's residential culture."), ("首批住户是谁？", "Who were the first residents?", "现有公开资料没有完整的首批住户名单，暂无确切资料。", "The public sources used here do not provide a complete list of the first residents." )],
    "09": [("平和打包厂属于什么遗产？", "What kind of heritage is the Pinghe Packing Factory?", "它是汉口开埠后商业贸易与工业生产留下的建筑遗存，现作为近代工业遗产理解。", "It is a surviving building from Hankou's modern trade and industrial production, understood here as industrial heritage."), ("它和汉口贸易有什么关系？", "How was it related to Hankou trade?", "公开资料将它与汉口近代商业贸易和工业生产的城市记忆联系起来。", "Public materials connect it with the urban memory of Hankou's modern trade and industrial production."), ("早期主要出口商品的比例是多少？", "What was the proportion of its early export goods?", "现有公开资料没有给出可核验的精确比例，暂无确切资料。", "The public sources used here do not provide a verifiable exact proportion." )],
    "10": [("巴公房子是什么类型的建筑？", "What kind of building is Bagong House?", "它是江岸近代居住建筑的代表性遗存。", "It is a representative surviving residence from modern Jiang'an."), ("为什么要把建筑和街区一起看？", "Why should the building be understood with its street?", "建筑本体和街区关系能更完整地说明汉口近代生活方式，不能只依赖单一名人故事。", "The building and its relationship to the street give a fuller picture of modern Hankou life than a single-person legend."), ("最初住户的完整名单能查到吗？", "Can the complete list of its first residents be found?", "现有公开资料没有完整的最初住户名单，暂无确切资料。", "The public sources used here do not provide a complete list of its first residents." )],
}
DEFAULT_QUESTIONS = [("这栋建筑有什么故事？", "What is the story of this building?", "公开资料支持的摘要已显示在上方。具体细节请以来源链接和现场文保标识为准。", "The cited summary is shown above. Please use the source link and on-site heritage signage for details."), ("这栋建筑现在是什么状态？", "What is its current status?", "当前页面只陈述公开资料确认的历史身份，开放状态请以现场公告为准。", "This page states only the documented historical identity. Current access should follow on-site notices."), ("还有哪些信息没有确认？", "What is still uncertain?", "页面已把公开资料无法稳定核实的细节标为“暂无确切资料”。", "Details that cannot be reliably verified in public sources are marked as unconfirmed." )]


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, title TEXT NOT NULL, scope TEXT NOT NULL, url TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS buildings (id TEXT PRIMARY KEY, name TEXT NOT NULL, en_name TEXT NOT NULL, district TEXT NOT NULL, image TEXT NOT NULL, source_id TEXT NOT NULL, answer_zh TEXT NOT NULL, answer_en TEXT NOT NULL, FOREIGN KEY(source_id) REFERENCES sources(id));
        CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, building_id TEXT NOT NULL, sort_order INTEGER NOT NULL, question_zh TEXT NOT NULL, question_en TEXT NOT NULL, answer_zh TEXT NOT NULL, answer_en TEXT NOT NULL, FOREIGN KEY(building_id) REFERENCES buildings(id));
        """)
        if conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 0:
            conn.executemany("INSERT INTO sources VALUES (?, ?, ?, ?)", SOURCES)
        if conn.execute("SELECT COUNT(*) FROM buildings").fetchone()[0] == 0:
            conn.executemany("INSERT INTO buildings VALUES (?, ?, ?, ?, ?, ?, ?, ?)", BUILDINGS)
        expected_question_count = sum(len(QUESTIONS.get(building_id, DEFAULT_QUESTIONS)) for building_id, *_ in BUILDINGS)
        existing_question_count = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        if existing_question_count != expected_question_count:
            conn.execute("DELETE FROM questions")
            rows = []
            for building_id, *_ in BUILDINGS:
                items = QUESTIONS.get(building_id, DEFAULT_QUESTIONS)
                rows.extend((building_id, i, *item) for i, item in enumerate(items))
            conn.executemany("INSERT INTO questions (building_id, sort_order, question_zh, question_en, answer_zh, answer_en) VALUES (?, ?, ?, ?, ?, ?)", rows)
        for building_id, _, _, _, image, source_id, *_ in BUILDINGS:
            conn.execute("UPDATE buildings SET image = ?, source_id = ? WHERE id = ?", (image, source_id, building_id))
        for source_id, title, scope, url in SOURCES:
            conn.execute("INSERT INTO sources (id, title, scope, url) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET title = excluded.title, scope = excluded.scope, url = excluded.url", (source_id, title, scope, url))


def source_dict(row: sqlite3.Row) -> dict:
    return dict(row)


def building_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    item = dict(row)
    item["source"] = item.pop("source_id")
    item["questions"] = [dict(q) for q in conn.execute("SELECT id, sort_order, question_zh AS zh, question_en AS en, answer_zh, answer_en FROM questions WHERE building_id = ? ORDER BY sort_order", (row["id"],))]
    material_ids = MATERIAL_SOURCE_IDS.get(row["id"], [item["source"]])
    material_rows = conn.execute(
        f"SELECT * FROM sources WHERE id IN ({','.join('?' for _ in material_ids)})",
        material_ids,
    ).fetchall()
    materials_by_id = {source["id"]: dict(source) for source in material_rows}
    item["materials"] = [materials_by_id[source_id] for source_id in material_ids if source_id in materials_by_id]
    return item


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_json(self, payload: dict | list, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_audio(self, body: bytes) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def synthesize_speech(self, text: str, lang: str) -> bytes:
        if edge_tts is None:
            raise RuntimeError("edge-tts is not installed")
        voice = VOICE_MAP[lang]
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(prefix="jiang-voice-", suffix=".mp3", delete=False) as handle:
                temp_path = Path(handle.name)
            asyncio.run(edge_tts.Communicate(text=text, voice=voice).save(str(temp_path)))
            return temp_path.read_bytes()
        finally:
            if temp_path:
                temp_path.unlink(missing_ok=True)

    def do_GET(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        with get_connection() as conn:
            if path == "/api/health":
                return self.send_json({"ok": True, "database": str(DB_PATH.name)})
            if path == "/api/sources":
                return self.send_json([source_dict(r) for r in conn.execute("SELECT * FROM sources ORDER BY id")])
            if path == "/api/buildings":
                return self.send_json([building_dict(conn, r) for r in conn.execute("SELECT * FROM buildings ORDER BY id")])
            if path.startswith("/api/buildings/"):
                building_id = path.rsplit("/", 1)[-1]
                row = conn.execute("SELECT * FROM buildings WHERE id = ?", (building_id,)).fetchone()
                return self.send_json(building_dict(conn, row) if row else {"error": "building_not_found"}, HTTPStatus.OK if row else HTTPStatus.NOT_FOUND)
        if path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path.rstrip("/")
        if path not in {"/api/ask", "/api/chat", "/api/speech"}:
            return self.send_json({"error": "route_not_found"}, HTTPStatus.NOT_FOUND)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or "{}")
        except (ValueError, json.JSONDecodeError):
            return self.send_json({"error": "invalid_json"}, HTTPStatus.BAD_REQUEST)
        building_id = str(payload.get("building_id", ""))
        question_id = payload.get("question_id")
        lang = "en" if payload.get("lang") == "en" else "zh"
        if path == "/api/speech":
            text = str(payload.get("text", "")).strip()
            if not text:
                return self.send_json({"error": "text_required"}, HTTPStatus.BAD_REQUEST)
            try:
                return self.send_audio(self.synthesize_speech(text, lang))
            except Exception as exc:
                return self.send_json({"error": "speech_unavailable", "detail": str(exc)}, HTTPStatus.SERVICE_UNAVAILABLE)
        with get_connection() as conn:
            if path == "/api/chat":
                message = str(payload.get("message", "")).strip()
                if not message:
                    return self.send_json({"error": "message_required"}, HTTPStatus.BAD_REQUEST)
                candidates = conn.execute("SELECT * FROM buildings ORDER BY id").fetchall()
                lowered = message.lower()
                aliases = {
                    "八七会议": "01", "八七会址": "01", "八路军办事处": "02", "武汉办事处": "02",
                    "宋庆龄旧居": "03", "宋庆龄故居": "03", "新四军军部": "04", "美国领事馆": "05",
                    "怡和洋行": "06", "东正教堂": "07", "咸安坊": "08", "平和打包厂": "09", "巴公房子": "10",
                }
                detected = next((candidate for candidate in candidates if candidate["name"].lower() in lowered or candidate["en_name"].lower() in lowered), None)
                if not detected:
                    detected_id = next((target_id for alias, target_id in aliases.items() if alias.lower() in lowered), None)
                    detected = next((candidate for candidate in candidates if candidate["id"] == detected_id), None) if detected_id else None
                selected = detected or (conn.execute("SELECT * FROM buildings WHERE id = ?", (building_id,)).fetchone() if building_id else None)
                if detected:
                    building_id = detected["id"]
                if not selected:
                    return self.send_json({"building_id": "", "answer": "请先从下方选择一栋建筑，我会围绕这栋房子的公开史料继续回答。", "source_id": ""})
                rows = conn.execute("SELECT * FROM questions WHERE building_id = ? ORDER BY sort_order", (building_id,)).fetchall()
                matched = next((row for row in rows if row["question_zh"] in message or row["question_en"].lower() in lowered), None)
                if matched:
                    answer = matched["answer_en"] if lang == "en" else matched["answer_zh"]
                elif any(key in message for key in ("在哪", "位置", "地址", "怎么去", "where", "location", "address")):
                    if lang == "en":
                        answer = f"This site is located in {selected['district']}. Please confirm the exact entrance and current access information on the cited page or on-site notice."
                    else:
                        answer = f"这处建筑位于{selected['district']}。具体入口和当前开放信息，请以对应来源页面及现场公告为准。"
                elif any(key in message for key in ("来源", "出处", "依据", "哪里", "source", "cite")):
                    answer = "这栋建筑的公开出处已经附在这条回答下方，请点击“查看公开来源”打开对应页面。" if lang == "zh" else "The cited public source is attached below this answer. Open it to read the corresponding page."
                elif any(key in message for key in ("现在", "开放", "参观", "能进", "open", "visit")):
                    answer = "当前页面只陈述公开资料确认的历史身份，开放时间和现场参观规则请以当天公告为准。" if lang == "zh" else "This page states only the documented historical identity. Follow the day's notice for opening hours and visitor rules."
                else:
                    answer = selected["answer_en"] if lang == "en" else selected["answer_zh"]
                source_id = conn.execute("SELECT source_id FROM buildings WHERE id = ?", (building_id,)).fetchone()[0]
                return self.send_json({"building_id": building_id, "answer": answer, "source_id": source_id})
            row = conn.execute("SELECT * FROM questions WHERE id = ? AND building_id = ?", (question_id, building_id)).fetchone()
            if not row:
                row = conn.execute("SELECT * FROM questions WHERE building_id = ? ORDER BY sort_order LIMIT 1", (building_id,)).fetchone()
            if not row:
                return self.send_json({"error": "question_not_found"}, HTTPStatus.NOT_FOUND)
            return self.send_json({"building_id": building_id, "question_id": row["id"], "answer": row["answer_en"] if lang == "en" else row["answer_zh"], "source_id": conn.execute("SELECT source_id FROM buildings WHERE id = ?", (building_id,)).fetchone()[0]})


if __name__ == "__main__":
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", 8080), Handler)
    print(f"江岸老街故事讲解智能体 running at http://127.0.0.1:8080")
    print(f"SQLite database: {DB_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
