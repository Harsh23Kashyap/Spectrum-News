# Task 2
There are a number of folders here, each with a specific role.
This File will guide you through it.

### 1) First Test
This is has the code and files related to the first scraping test. It contains code on how the Ground News page of Washington Post was scraped.
It also contains initial few scrape results under the files section. 
The important "storage_state.json" file is in the files section.
It has the following functions: 
1) Stores authentication cookies and local storage
2) Eliminates need for repeated logins
3) Enables reproducible, automated access to restricted content

### 2) Coding
This contains the scraping codes which often ran in batches of 50. It also contains the important "Advanced_Project_Scraping_0(First 5).ipynb" file because in this file I discovered the limits of my runtime and changed the batch size to 50.

### 3) Datasets
This folder contains the outputs of the "Coding" folder python codes. There are 2 folders in this:
1) JSON
2) JSONL

To better view the outputs, check out the JSONL outputs.

### 4) Output Combine
This folder contains Code and Datasets achieved after merging the outputs of the scraping.
This also eliminated the duplicates and gave a unique dataset. 

### 5) Cleaned Dataset
This folder was required because the scraping output had a lot of unknowns. The code was struggling with getting outlet names and Bias/Factuality ratings for some sources. Hence, an updated code was run to separate the successful and unsuccessful scrapes. The unsuccessful scrapes had URLs but no Factuality or Bias ratings. The updated scraping code solved this. It tried to 
1) Get outlet names
2) Factuality and bias ratings (if Ground News assigned any)

This folder had 2 folders in it:
1) Coding: The updated scraping code
2) Final Dataset
3) Analysis: Contains code showing a few statistics of the final dataset.

The latter had sub folders itself. 
1) Success: The sources from the original scraping dataset which had no issues.
2) Failed: The sources from the original scraping dataset which had  no outlet names and no Factuality/Bias ratings.
3) Failed but Successful: The sources which were in the Failed file. Outlet names were scraped along with Factuality/Bias ratings if they were present. 
4) Dataset runs: This contained the Final Datasets after merging the successful entries and "Failed but Successful" entries. Each outlet also had ids.

### 6) Corrected Scraping
For further scraping with updated code.
