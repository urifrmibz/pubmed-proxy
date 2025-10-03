from fastapi import FastAPI, HTTPException
import httpx, xmltodict, os

app = FastAPI()
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
NCBI_TOOL = "vet-evidence-agent"
NCBI_EMAIL = os.getenv("NCBI_EMAIL", "your_email@example.com")  # pon tu email

@app.get("/health")
def health():
    return {"ok": True}

def _client():
    # client con timeout y UA decente
    return httpx.Client(timeout=30, headers={"User-Agent": f"{NCBI_TOOL} ({NCBI_EMAIL})"})

@app.get("/pubmed/search")
def search_pubmed(q: str, year_from: int = 2015, retmax: int = 20):
    term = f"({q}) AND ({year_from}:3000[dp])"
    params = {
        "db": "pubmed",
        "term": term,
        "retmax": str(retmax),
        "retmode": "json",
        "tool": NCBI_TOOL,
        "email": NCBI_EMAIL,
    }
    with _client() as c:
        r = c.get(f"{BASE}esearch.fcgi", params=params)
    r.raise_for_status()
    ids = r.json().get("esearchresult", {}).get("idlist", [])
    return {"pmids": ids}

@app.get("/pubmed/article")
def fetch_pubmed_details(pmid: str):
    params = {
        "db": "pubmed",
        "id": pmid,
        "retmode": "xml",
        "tool": NCBI_TOOL,
        "email": NCBI_EMAIL,
    }
    with _client() as c:
        r = c.get(f"{BASE}efetch.fcgi", params=params)
    r.raise_for_status()
    data = xmltodict.parse(r.text)

    try:
        art = data["PubmedArticleSet"]["PubmedArticle"]["MedlineCitation"]["Article"]
        titulo = art.get("ArticleTitle", "")
        journal = art.get("Journal", {})
        revista = journal.get("Title", "")
        pubdate = journal.get("JournalIssue", {}).get("PubDate", {})
        año = pubdate.get("Year")
        # DOI
        doi = None
        for iden in (art.get("ELocationID") if isinstance(art.get("ELocationID"), list) else [art.get("ELocationID")]):
            if isinstance(iden, dict) and iden.get("@EIdType", "").lower() == "doi":
                doi = iden.get("#text")
        # PMCID
        pmcid = None
        aidlist = data["PubmedArticleSet"]["PubmedArticle"].get("PubmedData", {}).get("ArticleIdList", {}).get("ArticleId", [])
        if isinstance(aidlist, dict):
            aidlist = [aidlist]
        for aid in aidlist:
            if isinstance(aid, dict) and aid.get("@IdType") == "pmc":
                pmcid = aid.get("#text")
        # Abstract (puede ser lista de secciones)
        resumen_raw = art.get("Abstract", {}).get("AbstractText")
        if isinstance(resumen_raw, list):
            resumen = " ".join([x if isinstance(x, str) else x.get("#text", "") for x in resumen_raw])
        elif isinstance(resumen_raw, dict):
            resumen = resumen_raw.get("#text", "")
        else:
            resumen = resumen_raw or ""

        return {
            "pmid": pmid,
            "titulo": titulo,
            "revista": revista,
            "año": int(año) if (isinstance(año, str) and año.isdigit()) else None,
            "doi": doi,
            "pmcid": pmcid,
            "resumen": resumen.strip()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al parsear: {e}")

@app.get("/pubmed/fulltext")
def get_fulltext(pmcid: str):
    # Placeholder: implementar si quieres raspar PMC (XML) para Results/Conclusions
    return {"pmcid": pmcid, "secciones": []}
