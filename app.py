from flask import Flask, jsonify, render_template_string
import sqlite3
import urllib.request
import html
import re
import xml.etree.ElementTree as ET
import threading
import time
import ssl
import os

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('real_osint.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT,
            title TEXT,
            content TEXT,
            is_relevant_to_ethiopia BOOLEAN,
            ai_analysis TEXT,
            ethiopian_impact TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def clean_html(raw_html):
    cleanr = re.compile('<.*?>')
    cleandtext = re.sub(cleanr, '', raw_html)
    return html.unescape(cleandtext).strip()

def analyze_global_impact_on_ethiopia(title):
    title_lower = title.lower()
    
    if any(w in title_lower for w in ['ship', 'hormuz', 'red sea', 'yemen', 'houthi', 'middle east', 'suez', 'oil', 'blockade', 'maritime']):
        analysis = f"ዓለም አቀፍ ዜና: '{title}' — የዓለም የባህር ማጓጓዣ እና የኢነርጂ ማዕከላት ላይ ውጥረት መፈጠሩን ያሳያል።"
        ethiopian_impact = "🇪🇹 ለኢትዮጵያ ያለው ተጽዕኖ: የቀይ ባህር እና የባብ አል-መንዳብ መስመሮች አለመረጋጋት የኢትዮጵያን የውጪ ንግድ (ከጅቡቲ ወደብ ጋር ያለውን ትስስር) ውድ ሊያደርገውና የነዳጅ ዋጋ ንረት እንዲባባስ ሊያደርግ ይችላል።"
        return analysis, ethiopian_impact, True

    elif any(w in title_lower for w in ['nile', 'gerd', 'dam', 'water', 'egypt', 'sudan', 'nile basin']):
        analysis = f"ዓለም አቀፍ/ቀጠናዊ ዜና: '{title}' — በናይል ወንዝ እና በውሃ ሃብት አጠቃቀም ዙሪያ የጂኦፖለቲካ ውጥረት መፈጠሩን ያሳያል።"
        ethiopian_impact = "🇪🇹 ለኢትዮጵያ ያለው ተጽዕኖ: የታላቁ የኢትዮጵያ ህዳሴ ግድብ (GERD) አፈጻጸም እና የውሃ ሙሌት ሂደት ከጎረቤት አገራት (ግብፅ እና ሱዳን) ዲፕሎማሲያዊ እና ስትራቴጂካዊ ግንኙነት ጋር በቀጥታ ይያያዛል።"
        return analysis, ethiopian_impact, True

    elif any(w in title_lower for w in ['brics', 'imf', 'world bank', 'debt', 'loan', 'inflation', 'dollar', 'economy', 'g20']):
        analysis = f"ዓለም አቀፍ ዜና: '{title}' — የዓለም አቀፍ የፋይናንስ ተቋማት እና የኢኮኖሚ ህብረቶች አካሄድ መለወጡን ያሳያል።"
        ethiopian_impact = "🇪🇹 ለኢትዮጵያ ያለው ተጽዕኖ: ከ IMF ወይም ከዓለም ባንክ የሚደረጉ ብድሮች፣ የዕዳ ማሻሻያ ውጥኖች እና የብሪክስ (BRICS) አባልነት ጥቅሞች ላይ ቀጥተኛ ተጽዕኖ ይፈጥራል።"
        return analysis, ethiopian_impact, True

    elif any(w in title_lower for w in ['ethiopia', 'addis ababa', 'horn of africa', 'sudan', 'somalia', 'nile']):
        analysis = f"የሀገር ውስጥ/ቀጠናዊ ዜና: '{title}' — በቀጥታ በኢትዮጵያ እና በምስራቅ አፍሪካ ቀጠና ላይ የተከሰተ ወቅታዊ ጉዳይ ነው።"
        ethiopian_impact = "🇪🇹 ለኢትዮጵያ ያለው ተጽዕኖ: የሀገር ውስጥ ፖለቲካዊ፣ የጸጥታ ወይም የዲፕሎማሲ አካሄዶች ላይ ቀጥተኛ መዋቅራዊ ለውጥ የሚያመጣ ነው።"
        return analysis, ethiopian_impact, True

    else:
        analysis = f"ዓለም አቀፍ ዜና: '{title}' — አጠቃላይ ዓለም አቀፍ ክስተት።"
        ethiopian_impact = "🇪🇹 ለኢትዮጵያ ያለው ተጽዕኖ: በኢትዮጵያ የውስጥ ኢኮኖሚ ወይም ጸጥታ ላይ ቀጥተኛ እና የሚታይ አጣዳፊ ተጽዕኖ አይኖረውም።"
        return analysis, ethiopian_impact, False

def fetch_real_rss_news():
    rss_feeds = [
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://www.africanews.com/feed/",
        "https://english.alarabiya.net/rss.xml",
        "https://ethiopia-insight.com/feed/",
        "https://allafrica.com/tools/headlines/rdf/ethiopia/headlines.rdf"
    ]
    
    conn = sqlite3.connect('real_osint.db')
    cursor = conn.cursor()
    
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for feed_url in rss_feeds:
        try:
            req = urllib.request.Request(
                feed_url, 
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            )
            with urllib.request.urlopen(req, context=ctx, timeout=10) as response:
                xml_data = response.read()
                root = ET.fromstring(xml_data)
                
                for item in root.findall('.//{http://www.w3.org/2005/Atom}entry') or root.findall('.//item') or root.findall('{http://purl.org/rss/1.0/}item'):
                    is_atom = root.tag.endswith('feed') or 'atom' in root.tag.lower()
                    
                    title_elem = item.find('{http://www.w3.org/2005/Atom}title') if is_atom else (item.find('title') if item.find('title') is not None else item.find('{http://purl.org/rss/1.0/}title'))
                    link_elem = item.find('{http://www.w3.org/2005/Atom}link') if is_atom else (item.find('link') if item.find('link') is not None else item.find('{http://purl.org/rss/1.0/}link'))
                    
                    title = clean_html(title_elem.text) if title_elem is not None and title_elem.text else ""
                    
                    if is_atom and link_elem is not None:
                        link = link_elem.attrib.get('href', feed_url)
                    elif link_elem is not None and link_elem.text:
                        link = link_elem.text.strip()
                    else:
                        link = feed_url
                        
                    if not title or len(title) < 8:
                        continue
                            
                    cursor.execute('SELECT id FROM articles WHERE url = ?', (link,))
                    if not cursor.fetchone():
                        analysis, ethiopian_impact, is_relevant = analyze_global_impact_on_ethiopia(title)
                        
                        source_name = "Global Web"
                        if "aljazeera" in feed_url: source_name = "Al Jazeera"
                        elif "bbci" in feed_url: source_name = "BBC"
                        elif "africanews" in feed_url: source_name = "Africanews"
                        elif "alarabiya" in feed_url: source_name = "Al Arabiya"
                        elif "ethiopia-insight" in feed_url: source_name = "Ethiopia Insight"
                        elif "allafrica" in feed_url: source_name = "AllAfrica Ethiopia"

                        cursor.execute('''
                            INSERT INTO articles (url, title, content, is_relevant_to_ethiopia, ai_analysis, ethiopian_impact)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', (link, title, f"ምንጭ: {source_name}", is_relevant, analysis, ethiopian_impact))
                        conn.commit()
        except:
            continue
            
    conn.close()

def background_scheduler():
    while True:
        try:
            fetch_real_rss_news()
        except:
            pass
        time.sleep(60)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Real RSS OSINT Dashboard</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0f172a; margin: 0; padding: 15px; color: #334155; }
        .container { max-width: 1200px; margin: auto; background: white; border-radius: 12px; box-shadow: 0 10px 25px rgba(0,0,0,0.3); overflow: hidden; }
        .hero-banner { background: linear-gradient(135deg, #1e3a8a, #0284c7); color: white; padding: 30px 20px; text-align: center; }
        .hero-banner h1 { margin: 0; font-size: 24px; font-weight: 700; }
        .hero-banner p { margin: 8px 0 0 0; font-size: 13px; color: #bae6fd; }
        .content-body { padding: 20px; }
        .status-bar { text-align: center; background: #f0fdf4; color: #166534; border: 1px solid #bbf7d0; padding: 10px; border-radius: 6px; margin-bottom: 20px; font-weight: 600; font-size: 13px; }
        .filter-btns { text-align: center; margin-bottom: 20px; }
        .filter-btn { padding: 9px 16px; margin: 4px; background: #e2e8f0; border: none; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 13px; color: #475569; }
        .filter-btn.active { background: #0284c7; color: white; }
        table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        th, td { border: 1px solid #e2e8f0; padding: 12px; text-align: left; vertical-align: top; font-size: 13px; }
        th { background: #f8fafc; color: #1e293b; font-weight: 600; }
        .badge-yes { background: #fee2e2; color: #991b1b; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; border: 1px solid #fca5a5; display: inline-block; }
        .badge-no { background: #f1f5f9; color: #64748b; padding: 4px 8px; border-radius: 4px; font-size: 11px; display: inline-block; }
        .ai-box { background: #f0f9ff; padding: 8px; border-left: 4px solid #0ea5e9; border-radius: 0 4px 4px 0; margin-top: 6px; font-size: 12px; color: #0369a1; }
        .impact-box { background: #fffbeb; padding: 8px; border-left: 4px solid #d97706; border-radius: 0 4px 4px 0; margin-top: 6px; font-size: 12px; color: #92400e; font-weight: 600; }
        a { color: #0284c7; text-decoration: none; }
    </style>
</head>
<body>
    <div class="container">
        <div class="hero-banner">
            <h1>⚡ 🇪🇹 OSINT & AI ጂኦፖለቲካዊ መረጃ ትንተና ዳሽቦርድ</h1>
            <p>የዓለም አቀፍ እና ቀጠናዊ ዜናዎች ቅኝት ከ AI የውጤት ትንተና ጋር</p>
        </div>
        <div class="content-body">
            <div class="status-bar">🟢 ሲስተሙ ከውጭ ዌብሳይቶች እውነተኛ ዜናዎችን እየቃኘ እና እየተነተነ ነው።</div>
            <div class="filter-btns">
                <button class="filter-btn active" onclick="filterArticles('all', this)">ሁሉንም አሳይ</button>
                <button class="filter-btn" onclick="filterArticles('relevant', this)">ቀጥተኛ ተጽዕኖ ያላቸውን</button>
                <button class="filter-btn" onclick="loadArticles()" style="background: #7c3aed; color: white;">🔄 አድስ</button>
            </div>
            <table>
                <thead>
                    <tr>
                        <th style="width: 35%;">ርዕስ እና ምንጭ</th>
                        <th style="width: 15%;">አግባብነት</th>
                        <th style="width: 50%;">AI ትንተና እና ለኢትዮጵያ ተጽዕኖ</th>
                    </tr>
                </thead>
                <tbody id="articlesTable">
                    <tr><td colspan="3" style="text-align:center; color:#64748b;">መረጃዎችን በመጫን ላይ...</td></tr>
                </tbody>
            </table>
        </div>
    </div>
    <script>
        let allData = [];
        let currentFilter = 'all';

        async function loadArticles() {
            try {
                let res = await fetch('/api/articles');
                allData = await res.json();
                renderTable(allData);
            } catch (e) {
                console.error("Error:", e);
                document.getElementById('articlesTable').innerHTML = `<tr><td colspan="3" style="text-align:center; color:red;">መረጃዎችን መጫን አልተቻለም</td></tr>`;
            }
        }

        function renderTable(data) {
            let tbody = document.getElementById('articlesTable');
            tbody.innerHTML = "";
            let filteredData = (currentFilter === 'relevant') ? data.filter(item => item.is_relevant) : data;

            if(!filteredData || filteredData.length === 0) {
                tbody.innerHTML = `<tr><td colspan="3" style="text-align:center; color:gray;">ምንም መረጃ የለም</td></tr>`;
                return;
            }

            filteredData.forEach(item => {
                let badge = item.is_relevant ? '<span class="badge-yes">አለው</span>' : '<span class="badge-no">የራቀ</span>';
                tbody.innerHTML += `<tr>
                    <td><b>${item.title}</b><br><small style="color:#64748b;">${item.content}</small><br><a href="${item.url}" target="_blank" style="font-size: 11px; font-weight:600;">ምንጭ ↗</a></td>
                    <td>${badge}</td>
                    <td>
                        <div class="ai-box">${item.analysis}</div>
                        <div class="impact-box">${item.ethiopian_impact}</div>
                    </td>
                </tr>`;
            });
        }

        function filter_articles(type, btn) {} // placeholder
        function filterArticles(type, btn) {
            document.querySelectorAll('.filter-btn').forEach(b => { 
                if(!b.style.background.includes('rgb(124')) b.classList.remove('active'); 
            });
            btn.classList.add('active');
            currentFilter = type;
            renderTable(allData);
        }

        setInterval(loadArticles, 10000);
        loadArticles();
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/articles')
def get_articles():
    conn = sqlite3.connect('real_osint.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, url, title, content, is_relevant_to_ethiopia, ai_analysis, ethiopian_impact FROM articles ORDER BY id DESC LIMIT 50')
    rows = cursor.fetchall()
    conn.close()
    
    articles_list = []
    for row in rows:
        articles_list.append({
            "id": row[0], "url": row[1], "title": row[2], "content": row[3], 
            "is_relevant": bool(row[4]), "analysis": row[5], "ethiopian_impact": row[6]
        })
    return jsonify(articles_list)

if __name__ == '__main__':
    t = threading.Thread(target=background_scheduler, daemon=True)
    t.start()
    port = int(os.environ.get("PORT", 8000))
    app.run(host='0.0.0.0', port=port)
