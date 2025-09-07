# survivor-grid.py
# The purpose of this script is to extract game metrics from survivorgrid.com

import requests
from bs4 import BeautifulSoup
import pandas as pd
import os
from datetime import datetime
import argparse

def scrape_survivor_grid(week=1):
    """
    Scrape survivor grid data for a specific week
    
    Args:
        week (int): NFL week number (1-18)
    
    Returns:
        pandas.DataFrame: DataFrame containing team data
    """
    
    # URL for survivor grid (adjust based on actual site structure)
    url = f"https://survivorgrid.com/picks/week/{week}"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Find the main data table
        table = soup.find('table', {'id': 'grid'}) or soup.find('table', {'class': 'datatable'})
        
        if not table:
            raise ValueError("Could not find data table on the page")
        
        # Extract data from table
        data = []
        tbody = table.find('tbody')
        
        if not tbody:
            raise ValueError("Could not find table body")
        
        rows = tbody.find_all('tr')
        
        for row in rows:
            cells = row.find_all('td')
            
            if len(cells) < 4:  # Skip rows that don't have enough data
                continue
            
            # Extract team data
            team_data = {}
            
            # EV (Expected Value)
            ev_cell = cells[0]
            team_data['EV'] = float(ev_cell.get_text(strip=True))
            
            # Win % 
            wp_cell = cells[1]
            wp_text = wp_cell.get_text(strip=True).replace('%', '')
            team_data['Win_Pct'] = float(wp_text)
            
            # Pick %
            pp_cell = cells[2]
            pp_text = pp_cell.get_text(strip=True).replace('%', '')
            team_data['Pick_Pct'] = float(pp_text)
            
            # Team name
            team_cell = cells[3]
            team_name = team_cell.get_text(strip=True)
            
            # Remove result indicators (W) or (L) if present
            team_name = team_name.split('(')[0].strip()
            team_data['Team'] = team_name
            
            # Extract Future Value if available (usually last column)
            if len(cells) > 4:
                fv_cell = cells[-1]
                # Future value is represented by star rating width
                star_div = fv_cell.find('div', {'class': 'starrating'})
                if star_div and star_div.get('style'):
                    style = star_div.get('style')
                    # Extract width value from style
                    if 'width:' in style:
                        width_str = style.split('width:')[1].split('px')[0].strip()
                        try:
                            width = int(width_str)
                            # Convert pixel width to rating (assuming 80px = 5 stars)
                            team_data['Future_Value'] = round(width / 16, 1)  # 80px / 5 = 16px per star
                        except:
                            team_data['Future_Value'] = 0.0
                else:
                    team_data['Future_Value'] = 0.0
            
            # Extract current week's game info if available
            week_cells = cells[4:-1] if len(cells) > 5 else []
            current_week_cell = None
            
            # Look for the current week's game (week 1 would be index 0)
            if week <= len(week_cells):
                current_week_cell = week_cells[week - 1]
                
            if current_week_cell and current_week_cell.get_text(strip=True) != 'BYE':
                game_text = current_week_cell.get_text(strip=True)
                lines = game_text.split('\n')
                if len(lines) >= 2:
                    opponent = lines[0].strip()
                    spread = lines[1].strip()
                    team_data['Opponent'] = opponent
                    team_data['Spread'] = spread
                else:
                    team_data['Opponent'] = ''
                    team_data['Spread'] = ''
            else:
                team_data['Opponent'] = 'BYE' if current_week_cell and 'BYE' in current_week_cell.get_text() else ''
                team_data['Spread'] = ''
            
            # Add week number
            team_data['Week'] = week
            
            # Add timestamp
            team_data['Scraped_At'] = datetime.now().isoformat()
            
            data.append(team_data)
        
        # Create DataFrame
        df = pd.DataFrame(data)
        
        # Sort by EV descending
        df = df.sort_values('EV', ascending=False).reset_index(drop=True)
        
        return df
        
    except requests.RequestException as e:
        print(f"Error fetching data: {e}")
        return None
    except Exception as e:
        print(f"Error parsing data: {e}")
        return None

def save_to_csv(df, week):
    """
    Save DataFrame to CSV file in the data directory
    
    Args:
        df (pandas.DataFrame): Data to save
        week (int): Week number for filename
    """
    
    # Create data directory if it doesn't exist
    data_dir = '/Users/jasonjones/Dev/pick1-150/data'
    os.makedirs(data_dir, exist_ok=True)
    
    # Create filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'survivor_grid_week_{week}_{timestamp}.csv'
    filepath = os.path.join(data_dir, filename)
    
    # Save to CSV
    df.to_csv(filepath, index=False)
    print(f"Data saved to: {filepath}")
    
    # Also save as latest version without timestamp
    latest_filename = f'survivor_grid_week_{week}_latest.csv'
    latest_filepath = os.path.join(data_dir, latest_filename)
    df.to_csv(latest_filepath, index=False)
    print(f"Latest version saved to: {latest_filepath}")
    
    return filepath

def main():
    """
    Main function to run the scraper
    """
    parser = argparse.ArgumentParser(description='Scrape survivor grid data')
    parser.add_argument('--week', type=int, default=1, help='NFL week to scrape (1-18)')
    args = parser.parse_args()
    
    print(f"Scraping survivor grid data for week {args.week}...")
    
    # Scrape data
    df = scrape_survivor_grid(args.week)
    
    if df is not None and not df.empty:
        print(f"Successfully scraped {len(df)} teams")
        
        # Display top 10 teams by EV
        print("\nTop 10 teams by Expected Value:")
        print(df[['Team', 'EV', 'Win_Pct', 'Pick_Pct', 'Future_Value']].head(10).to_string(index=False))
        
        # Save to CSV
        filepath = save_to_csv(df, args.week)
        
        # Display summary stats
        print(f"\nSummary Statistics:")
        print(f"Highest EV: {df['EV'].max():.2f} ({df.loc[df['EV'].idxmax(), 'Team']})")
        print(f"Highest Win %: {df['Win_Pct'].max():.1f}% ({df.loc[df['Win_Pct'].idxmax(), 'Team']})")
        print(f"Most Popular Pick: {df['Pick_Pct'].max():.1f}% ({df.loc[df['Pick_Pct'].idxmax(), 'Team']})")
        
        # Strategy recommendations based on ai.md guidelines
        print(f"\n=== STRATEGY RECOMMENDATIONS ===")
        
        # High EV picks for early weeks
        high_ev_picks = df[df['EV'] > 1.10]
        if not high_ev_picks.empty:
            print(f"\nHigh EV Picks (>1.10):")
            for _, team in high_ev_picks.iterrows():
                print(f"  {team['Team']}: EV={team['EV']:.2f}, W%={team['Win_Pct']:.1f}%, P%={team['Pick_Pct']:.1f}%")
        
        # Contrarian picks (low popularity, decent EV)
        contrarian_picks = df[(df['Pick_Pct'] < 20) & (df['EV'] > 1.0)]
        if not contrarian_picks.empty:
            print(f"\nContrarian Picks (P%<20%, EV>1.0):")
            for _, team in contrarian_picks.iterrows():
                print(f"  {team['Team']}: EV={team['EV']:.2f}, W%={team['Win_Pct']:.1f}%, P%={team['Pick_Pct']:.1f}%")
        
        # High future value teams to preserve
        high_fv_teams = df[df['Future_Value'] > 3.0].sort_values('Future_Value', ascending=False)
        if not high_fv_teams.empty:
            print(f"\nHigh Future Value Teams to Preserve:")
            for _, team in high_fv_teams.head(5).iterrows():
                print(f"  {team['Team']}: FV={team['Future_Value']:.1f}, EV={team['EV']:.2f}")
        
    else:
        print("Failed to scrape data")

if __name__ == "__main__":
    main()