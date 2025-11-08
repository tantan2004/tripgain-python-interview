import pandas as pd
df=pd.read_csv('matches.csv')
#q1
total_matches=df['id'].value_counts().sum()
print(f"Total number of matches:{total_matches}")
print(f"Column names:\n{df.columns}")
print(f"First 5 rows:\n{df.head(5)}")
print(f"Description:\n{df.describe()}")
''' Q2. Which player has won the most “Player of the Match” awards in games decided on the final ball?
 (i.e., matches won by just 1 run or 1 wicket).'''
condition = df[(df['win_by_runs'] == 1) | (df['win_by_wickets'] == 1)]
top_player = condition['player_of_match'].value_counts().head(1)
print(top_player)
'''3. At Wankhede Stadium, is it more common to win by batting first (runs) or by batting second 
(wickets)?'''
wankhede=df[(df['venue']=='Wankhede Stadium')]
bat_first=len(wankhede[wankhede['win_by_runs']>0])
bat_second=len(wankhede[wankhede['win_by_wickets']>0])
if(bat_first>bat_second):
    print("Common to win by batting first")
else:
    print("Common by batting second")

'''Q4. Which team has the highest number of wins where the victory margin was greater than 50 runs? '''
margin=df[(df['win_by_runs']>50)]
winner_counts = margin['winner'].dropna().value_counts()

if not winner_counts.empty:
    top_team = winner_counts.idxmax()
    top_count = winner_counts.max()
    print(f"{top_team} has the most wins by >50 runs ({top_count} wins).")
else:
    print("No matches with win_by_runs > 50 found.")


'''5. How many times has the team that won the toss also set a target and won the match?'''
toss_bat_win = df[(df['toss_winner'] == df['winner']) & (df['toss_decision'] == 'bat')]
teams = toss_bat_win['toss_winner'].unique()
print("Teams that won toss, batted first and won the match:")
for team in teams:
    print(team)
'''Q6. Which of the two umpires (umpire1 or umpire2) has officiated more matches involving the 
Kolkata Knight Riders?'''
kkr_matches = df[(df['team1'] == 'Kolkata Knight Riders') | (df['team2'] == 'Kolkata Knight Riders')]
umpire1_counts = kkr_matches['umpire1'].value_counts()
umpire2_counts = kkr_matches['umpire2'].value_counts()
total_umpire_counts = umpire1_counts.add(umpire2_counts, fill_value=0)
top_umpire = total_umpire_counts.idxmax()
top_count = total_umpire_counts.max()
print(f"{top_umpire} has officiated the most matches involving KKR ({int(top_count)} matches).")
