# Ultra-Survival Focused Portfolio Generator
# Targeting 15+ week survival with maximum win probability focus

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import random
from dataclasses import dataclass
from collections import defaultdict
import yaml

@dataclass
class TeamOption:
    team: str
    ev: float
    win_pct: float
    pick_pct: float
    future_value: float
    week: int

@dataclass
class PortfolioEntry:
    entry_id: int
    portfolio_group: int
    week_1_pick: str
    full_season_sequence: List[str]
    full_season_sequence_names: str
    expected_survival_weeks: float
    win_probability: float
    theoretical_survival: float
    risk_tier: str

def load_config(config_path: str = "../../config/settings.yaml") -> Dict:
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r') as file:
            config = yaml.safe_load(file)
        return config
    except FileNotFoundError:
        print(f"❌ Configuration file not found: {config_path}")
        return {}
    except yaml.YAMLError as e:
        print(f"❌ Error parsing YAML configuration: {e}")
        return {}

class UltraSurvivalSimulator:
    def __init__(self, config_path: str = "../../config/settings.yaml"):
        self.config = load_config(config_path)
        
        # Load data
        data_file = self.config.get('data', {}).get('input_file', '../../ai-training/survivorgrid_week1_data.csv')
        self.df = pd.read_csv(data_file)
        self.team_names = self.config.get('team_names', {})
        
        # Ultra survival settings
        ultra_config = self.config.get('ultra_survival_optimization', {})
        self.min_weekly_win_pct = ultra_config.get('min_weekly_win_pct', 76.0)
        self.mid_season_min_win_pct = ultra_config.get('mid_season_min_win_pct', 78.0)
        self.late_season_min_win_pct = ultra_config.get('late_season_min_win_pct', 80.0)
        self.reject_below_win_pct = ultra_config.get('reject_below_win_pct', 70.0)
        
        # Team usage rules
        self.never_before_15 = set(ultra_config.get('never_use_before_week_15', ['KC', 'BUF']))
        self.never_before_13 = set(ultra_config.get('never_use_before_week_13', ['BAL', 'SF', 'PHI']))
        self.prefer_early = set(ultra_config.get('prefer_early', ['DEN', 'WSH', 'ARI']))
        
        # Elite teams (all preserved teams)
        self.all_elite = self.never_before_15.union(self.never_before_13)
        
        self.simulation_count = self.config.get('simulation', {}).get('monte_carlo_runs', 10000)

    def parse_week_data_ultra_conservative(self) -> Dict[int, Dict[str, TeamOption]]:
        """Parse data with ultra-conservative win probability boosting"""
        week_data = defaultdict(dict)
        
        for _, row in self.df.iterrows():
            try:
                team = str(row['Team']).replace('"', '').strip()
                ev = float(str(row['EV']).replace('"', ''))
                win_pct = float(str(row['W%']).replace('"', ''))
                pick_pct = float(str(row['P%']).replace('"', ''))
                future_value = float(str(row['Future Value']).replace('"', ''))
                
                # Skip eliminated teams
                if str(row.get('Result', '')).strip() == 'L':
                    continue
                
                # Skip teams below absolute minimum
                if win_pct < self.reject_below_win_pct:
                    continue
                
                for week in range(1, 19):
                    week_col = f'Week {week}'
                    if week_col in row and pd.notna(row[week_col]):
                        matchup = str(row[week_col]).strip()
                        if matchup and matchup != 'BYE':
                            spread = self.extract_spread(matchup)
                            spread_win_pct = self.spread_to_win_probability(spread)
                            
                            # Use the better of season average or spread-based
                            base_win_pct = max(spread_win_pct, win_pct)
                            
                            # Apply ultra-conservative boosting for quality teams
                            if team in self.all_elite:
                                # Boost elite teams significantly
                                boosted_win_pct = min(84.0, base_win_pct * 1.08)
                            elif base_win_pct >= 75.0:
                                # Moderate boost for high-quality teams
                                boosted_win_pct = min(82.0, base_win_pct * 1.04)
                            else:
                                # Small boost for acceptable teams
                                boosted_win_pct = min(80.0, base_win_pct * 1.02)
                            
                            # Extra boost in late weeks for elite teams
                            if team in self.all_elite and week >= 13:
                                boosted_win_pct = min(85.0, boosted_win_pct * 1.03)
                            
                            week_data[week][team] = TeamOption(
                                team=team,
                                ev=ev,
                                win_pct=boosted_win_pct,
                                pick_pct=pick_pct / 18,
                                future_value=future_value,
                                week=week
                            )
            except (ValueError, TypeError):
                continue
                
        return week_data

    def extract_spread(self, matchup: str) -> float:
        """Extract point spread from matchup string"""
        try:
            if '+' in matchup:
                return -float(matchup.split('+')[1])
            elif '-' in matchup:
                return float(matchup.split('-')[1])
            else:
                return 0.0
        except Exception:
            return 0.0

    def spread_to_win_probability(self, spread: float) -> float:
        """Convert point spread to win probability with conservative bias"""
        if spread == 0:
            return 50.0
        # Use more conservative conversion for survival focus
        prob = 100 / (1 + np.exp(-spread / 3.5))  # Slightly more conservative than 3.3
        return max(15.0, min(85.0, prob))

    def generate_ultra_survival_sequence(self, week_data: Dict[int, Dict[str, TeamOption]]) -> List[str]:
        """Generate sequence optimized for maximum survival probability"""
        used_teams = set()
        picks = []
        
        for week in range(1, 19):
            available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                             if k not in used_teams}
            
            if not available_teams:
                # Emergency: very limited reuse
                available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                                 if v.win_pct >= 75.0}  # Only high-quality reuse
            
            if not available_teams:
                picks.append('BYE')
                continue
            
            pick = self.select_ultra_survival_pick(available_teams, week)
            picks.append(pick)
            used_teams.add(pick)
        
        return picks

    def select_ultra_survival_pick(self, available_teams: Dict[str, TeamOption], week: int) -> str:
        """Select team with ultra-survival optimization"""
        
        # Determine minimum win percentage threshold based on week
        if week <= 8:
            min_threshold = self.min_weekly_win_pct
        elif week <= 14:
            min_threshold = self.mid_season_min_win_pct
        else:
            min_threshold = self.late_season_min_win_pct
        
        # Apply preservation rules
        filtered_teams = {}
        for team, option in available_teams.items():
            # Skip if below threshold
            if option.win_pct < min_threshold:
                continue
            
            # Elite preservation rules
            if team in self.never_before_15 and week < 15:
                continue
            if team in self.never_before_13 and week < 13:
                continue
            
            filtered_teams[team] = option
        
        # If no teams meet criteria, relax constraints gradually
        if not filtered_teams:
            # Try with lower threshold
            for team, option in available_teams.items():
                if option.win_pct >= min_threshold - 3.0:
                    if not (team in self.never_before_15 and week < 15):
                        if not (team in self.never_before_13 and week < 13):
                            filtered_teams[team] = option
        
        if not filtered_teams:
            # Final fallback - just avoid very low win %
            filtered_teams = {k: v for k, v in available_teams.items() 
                            if v.win_pct >= 65.0}
        
        if not filtered_teams:
            filtered_teams = available_teams  # Ultimate fallback
        
        # Prefer early-use teams in early weeks
        if week <= 8:
            early_teams = {k: v for k, v in filtered_teams.items() 
                          if k in self.prefer_early}
            if early_teams:
                filtered_teams = early_teams
        
        # Select highest win percentage
        return max(filtered_teams.items(), key=lambda x: x[1].win_pct)[0]

    def calculate_theoretical_survival(self, picks: List[str], 
                                     week_data: Dict[int, Dict[str, TeamOption]]) -> float:
        """Calculate theoretical survival probability"""
        cumulative_prob = 1.0
        
        for week, pick in enumerate(picks, 1):
            if pick == 'BYE':
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return 0.0
            
            win_prob = team_data.win_pct / 100
            cumulative_prob *= win_prob
            
        return cumulative_prob

    def monte_carlo_evaluation(self, picks: List[str], 
                              week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[float, float]:
        """Monte Carlo simulation"""
        total_weeks = 0
        wins = 0
        
        for _ in range(self.simulation_count):
            weeks_survived, won = self.simulate_season_outcome(picks, week_data)
            total_weeks += weeks_survived
            if won:
                wins += 1
        
        avg_survival = total_weeks / self.simulation_count
        win_probability = wins / self.simulation_count
        
        return avg_survival, win_probability

    def simulate_season_outcome(self, picks: List[str], 
                               week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[int, bool]:
        """Simulate single season outcome"""
        for week, pick in enumerate(picks, 1):
            if pick == 'BYE':
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return week - 1, False
            
            win_prob = team_data.win_pct / 100
            if random.random() > win_prob:
                return week, False
        
        return 18, True

    def generate_ultra_survival_portfolio(self) -> pd.DataFrame:
        """Generate ultra survival-optimized portfolio"""
        print("🏈 Starting Ultra-Survival 18-Week Season Simulation...")
        print(f"📊 Running {self.simulation_count:,} Monte Carlo simulations per entry...")
        print(f"🎯 Target: 15+ week survival")
        print(f"🎯 Min win thresholds: Early={self.min_weekly_win_pct}%, Mid={self.mid_season_min_win_pct}%, Late={self.late_season_min_win_pct}%")
        
        week_data = self.parse_week_data_ultra_conservative()
        print(f"📅 Parsed data for {len(week_data)} weeks")
        
        all_entries = []
        
        # Generate 150 entries with focus on survival
        for entry_id in range(1, 151):
            group_id = ((entry_id - 1) // 25) + 1
            
            if entry_id % 25 == 1:
                print(f"\n🎯 Generating Ultra-Survival Group {group_id} (Entries {(group_id-1)*25+1}-{group_id*25})...")
            
            # Generate ultra-survival sequence
            picks = self.generate_ultra_survival_sequence(week_data)
            
            # Evaluate
            avg_survival, win_prob = self.monte_carlo_evaluation(picks, week_data)
            theoretical_survival = self.calculate_theoretical_survival(picks, week_data)
            
            # Convert to team names
            pick_names = [self.team_names.get(pick, pick) for pick in picks]
            sequence_str = ' → '.join(pick_names)
            
            # Risk tier based on theoretical survival
            if theoretical_survival > 0.05:
                risk_tier = 'ultra_safe'
            elif theoretical_survival > 0.03:
                risk_tier = 'very_safe'  
            elif theoretical_survival > 0.02:
                risk_tier = 'safe'
            elif theoretical_survival > 0.01:
                risk_tier = 'moderate'
            else:
                risk_tier = 'risky'
            
            entry = PortfolioEntry(
                entry_id=entry_id,
                portfolio_group=group_id,
                week_1_pick=picks[0],
                full_season_sequence=picks,
                full_season_sequence_names=sequence_str,
                expected_survival_weeks=avg_survival,
                win_probability=win_prob,
                theoretical_survival=theoretical_survival,
                risk_tier=risk_tier
            )
            
            all_entries.append(entry)
            
            # Show group summary every 25 entries
            if entry_id % 25 == 0:
                group_entries = all_entries[-25:]
                avg_win_prob = np.mean([e.win_probability for e in group_entries])
                avg_survival = np.mean([e.expected_survival_weeks for e in group_entries])
                avg_theoretical = np.mean([e.theoretical_survival for e in group_entries])
                print(f"   Average Win Probability: {avg_win_prob:.1%}")
                print(f"   Average Survival Weeks: {avg_survival:.1f}")
                print(f"   Average Theoretical Survival: {avg_theoretical:.2%}")
        
        # Convert to DataFrame
        portfolio_df = pd.DataFrame([
            {
                'Entry_ID': entry.entry_id,
                'Portfolio_Group': entry.portfolio_group,
                'Week_1_Pick': entry.week_1_pick,
                'Week_1_Team_Name': self.team_names.get(entry.week_1_pick, entry.week_1_pick),
                'Full_Season_Sequence': ' → '.join(entry.full_season_sequence),
                'Full_Season_Team_Names': entry.full_season_sequence_names,
                'Expected_Survival_Weeks': round(entry.expected_survival_weeks, 2),
                'Win_Probability': round(entry.win_probability, 4),
                'Theoretical_Survival': round(entry.theoretical_survival, 4),
                'Risk_Tier': entry.risk_tier
            }
            for entry in all_entries
        ])
        
        return portfolio_df

def main():
    """Main execution function"""
    try:
        simulator = UltraSurvivalSimulator()
        portfolio_df = simulator.generate_ultra_survival_portfolio()
        
        # Save results
        output_file = '../../portfolio_ultra_survival_150entries.csv'
        portfolio_df.to_csv(output_file, index=False)
        
        # Enhanced analysis
        print(f"\n🎉 Ultra-Survival Portfolio Generated!")
        print(f"📁 Saved to: {output_file}")
        print(f"\n📈 Portfolio Summary:")
        print(f"   Total Entries: {len(portfolio_df)}")
        print(f"   Average Win Probability: {portfolio_df['Win_Probability'].mean():.2%}")
        print(f"   Average Theoretical Survival: {portfolio_df['Theoretical_Survival'].mean():.2%}")
        print(f"   Expected Season Winners: {portfolio_df['Win_Probability'].sum():.1f}")
        print(f"   Average Survival Weeks: {portfolio_df['Expected_Survival_Weeks'].mean():.1f}")
        
        # Survival analysis
        survival_10_plus = len(portfolio_df[portfolio_df['Expected_Survival_Weeks'] >= 10])
        survival_12_plus = len(portfolio_df[portfolio_df['Expected_Survival_Weeks'] >= 12])
        survival_15_plus = len(portfolio_df[portfolio_df['Expected_Survival_Weeks'] >= 15])
        
        print(f"\n🎯 Survival Analysis:")
        print(f"   Entries Surviving 10+ Weeks: {survival_10_plus} ({survival_10_plus/150*100:.1f}%)")
        print(f"   Entries Surviving 12+ Weeks: {survival_12_plus} ({survival_12_plus/150*100:.1f}%)")
        print(f"   Entries Surviving 15+ Weeks: {survival_15_plus} ({survival_15_plus/150*100:.1f}%)")
        
        # Theoretical analysis
        theoretical_5_plus = len(portfolio_df[portfolio_df['Theoretical_Survival'] >= 0.05])
        theoretical_3_plus = len(portfolio_df[portfolio_df['Theoretical_Survival'] >= 0.03])
        theoretical_2_plus = len(portfolio_df[portfolio_df['Theoretical_Survival'] >= 0.02])
        
        print(f"\n🧮 Theoretical Survival Analysis:")
        print(f"   Entries with 5%+ Theoretical Survival: {theoretical_5_plus}")
        print(f"   Entries with 3%+ Theoretical Survival: {theoretical_3_plus}")
        print(f"   Entries with 2%+ Theoretical Survival: {theoretical_2_plus}")
        
        print(f"\n🎯 Risk Tier Distribution:")
        risk_dist = portfolio_df['Risk_Tier'].value_counts()
        for tier, count in risk_dist.items():
            percentage = (count / len(portfolio_df)) * 100
            print(f"   {tier.capitalize()}: {count} entries ({percentage:.1f}%)")
        
        # Show best entries
        best_entries = portfolio_df.nlargest(5, 'Theoretical_Survival')
        print(f"\n🏆 Top 5 Theoretical Survival Entries:")
        for _, entry in best_entries.iterrows():
            print(f"   Entry {entry['Entry_ID']}: {entry['Theoretical_Survival']:.3%} theoretical, {entry['Expected_Survival_Weeks']:.1f} avg weeks")
        
        return portfolio_df
        
    except Exception as e:
        print(f"❌ Error generating portfolio: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    portfolio = main()
