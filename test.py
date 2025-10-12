import asyncio
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig
from bs4 import BeautifulSoup
import time
import csv

# -----------------------------------------------------------------------------
# CODE DE BASE
# -----------------------------------------------------------------------------

def crawl_get(url: str):
    """
    Fonction synchrone qui encapsule crawl4ai
    """
    
    async def _run():
        browser_config = BrowserConfig(
            headless=True,
            verbose=False
        )
        
        crawler_config = CrawlerRunConfig(
            wait_for="div.card-release-title",
            delay_before_return_html=3.0,
            page_timeout=30000
        )
        
        async with AsyncWebCrawler(config=browser_config) as crawler:
            result = await crawler.arun(url=url, config=crawler_config)
            return result
    
    return asyncio.run(_run())

# -----------------------------------------------------------------------------
# EXTRACTION DES DONNÉES
# -----------------------------------------------------------------------------

def extraire_albums_artistes(html_content):
    """
    Extrait les albums et artistes depuis le HTML avec les classes exactes
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    resultats = []
    
    # Chercher toutes les div avec la classe card-release-title
    titres_divs = soup.find_all('div', class_='card-release-title')
    
    print(f"  → {len(titres_divs)} titres trouvés")
    
    for titre_div in titres_divs:
        try:
            # Extraire le titre de l'album
            lien_titre = titre_div.find('a', class_='search_result_title')
            if not lien_titre:
                continue
            
            album = lien_titre.get('title', lien_titre.get_text(strip=True))
            
            # Trouver la div de l'artiste (juste après)
            artiste_div = titre_div.find_next_sibling('div', class_='card-artist-name')
            
            if artiste_div:
                # Chercher le lien de l'artiste
                lien_artiste = artiste_div.find('a')
                if lien_artiste:
                    artiste = lien_artiste.get('title', lien_artiste.get_text(strip=True))
                else:
                    # Si pas de lien, prendre le texte du span
                    span = artiste_div.find('span')
                    artiste = span.get('title', span.get_text(strip=True)) if span else "Inconnu"
            else:
                artiste = "Inconnu"
            
            # Ajouter à la liste si valide
            if album and album.strip():
                resultats.append({
                    'artiste': artiste.strip(),
                    'album': album.strip()
                })
        
        except Exception as e:
            print(f"  Erreur extraction : {e}")
            continue
    
    return resultats

# -----------------------------------------------------------------------------
# SCRAPING MULTI-PAGES
# -----------------------------------------------------------------------------

def scraper_discogs(page_debut=1, page_fin=200):
    """
    Scrape les pages de Discogs
    
    Args:
        page_debut: Numéro de la première page
        page_fin: Numéro de la dernière page
    """
    tous_les_albums = []
    url_base = "https://www.discogs.com/fr/search/?sort=have%2Cdesc&type=release&page=1"
    
    print("="*70)
    print("SCRAPER DISCOGS - Extraction Albums & Artistes")
    print("="*70)
    print(f"\nPages à scraper : {page_debut} à {page_fin}")
    print(f"Total : {page_fin - page_debut + 1} pages\n")
    
    for page in range(page_debut, page_fin + 1):
        print(f"{'='*70}")
        print(f"Page {page}/{page_fin}")
        print(f"{'='*70}")
        
        # Construction de l'URL
        url = f"{url_base}?page={page}"
        print(f"URL: {url}")
        
        try:
            # Récupération de la page
            print("Patiente un peu STP... C'est un peu long de scrapper !")
            response = crawl_get(url)
            
            # Extraction des données
            albums = extraire_albums_artistes(response.html)
            
            if not albums:
                print(f" Problème : Aucun album trouvé sur la page {page}.")
                
                # Sauvegarder le HTML pour diagnostic sur la première page
                if page == page_debut:
                    with open("debug_page.html", "w", encoding="utf-8") as f:
                        f.write(response.html)
                    print(f"  HTML sauvegardé dans debug_page.html pour diagnostic.")
                
                # Continuer quand même au cas où ce serait temporaire
                time.sleep(2)
                continue
            
            tous_les_albums.extend(albums)
            print(f"  ✓ {len(albums)} albums extraits")
            print(f"  Total cumulé : {len(tous_les_albums)} albums")
            
            # Afficher un exemple
            if albums:
                exemple = albums[0]
                print(f"  Exemple : {exemple['artiste']} - {exemple['album']}")
            
            # Pause pour ne pas surcharger le serveur
            time.sleep(1)
            
            # Sauvegarder périodiquement (tous les 10 pages)
            if page % 10 == 0:
                print(f"\n  Sauvegarde intermédiaire...")
                sauvegarder_csv(tous_les_albums, f'discogs_albums_backup_{page}.csv')
        
        except Exception as e:
            print(f"  Erreur sur la page {page}: {e}")
            import traceback
            traceback.print_exc()
            
            # Pause plus longue en cas d'erreur
            time.sleep(5)
            continue
    
    return tous_les_albums

# -----------------------------------------------------------------------------
# SAUVEGARDE
# -----------------------------------------------------------------------------

def sauvegarder_csv(albums, nom_fichier='discogs_albums.csv'):
    """Sauvegarde les albums dans un CSV"""
    if not albums:
        print("  Aucun album à sauvegarder")
        return
    
    with open(nom_fichier, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['artiste', 'album']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(albums)
    
    print(f"  ✓ {len(albums)} albums sauvegardés dans '{nom_fichier}'")

# -----------------------------------------------------------------------------
# EXÉCUTION
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*70)
    print("SCRAPER DISCOGS - Pages 1 à 200")
    print("="*70)
    
    # Confirmation avant de lancer un gros scraping
    choix = input("\nScraper 200 pages (ça peut prendre 10-15 min ou +) ? (oui/non) : ").strip().lower()
    
    if choix != 'oui':
        # Mode test sur quelques pages
        print("\nMode TEST activé")
        page_debut = int(input("Page de début (défaut=1) : ").strip() or "1")
        page_fin = int(input("Page de fin (défaut=3) : ").strip() or "3")
    else:
        page_debut = 1
        page_fin = 200
    
    print(f"\nDémarrage du scraping (pages {page_debut} à {page_fin})...\n")
    debut = time.time()
    
    # Scraping
    albums = scraper_discogs(page_debut=page_debut, page_fin=page_fin)
    
    duree = time.time() - debut
    
    # Résultats finaux
    print(f"\n{'='*70}")
    print(f"RÉSULTATS FINAUX")
    print(f"{'='*70}")
    print(f"Albums récupérés : {len(albums)}")
    print(f"Temps d'exécution : {duree/60:.2f} minutes ({duree:.0f} secondes)")
    print(f"Vitesse : {len(albums)/duree*60:.1f} albums/minute")
    
    if albums:
        print(f"\nAperçu des 15 premiers résultats :")
        print("-"*70)
        for i, album in enumerate(albums[:15], 1):
            print(f"{i:3d}. {album['artiste'][:30]:30s} - {album['album'][:35]}")
        
        if len(albums) > 15:
            print(f"\n... et {len(albums) - 15} autres albums")
        
        # Sauvegarde finale
        print(f"\nSauvegarde finale...")
        sauvegarder_csv(albums, 'discogs_albums_complet.csv')
        
        print(f"\n{'='*70}")
        print("Le SCRAPING EST GOOD !")
        print(f"{'='*70}")
        print(f"\nFichier final : discogs_albums_complet.csv")
        
    else:
        print("\n OULA : Aucun album trouvé")
        print("Vérifiez le fichier debug_page.html")