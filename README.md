                                                                                                    
                                                                                                    
                                                                                                    
                                                                                 **                 
                                                                             *#**++                 
                                                                          #*#**+++                  
                                                                        ###**+*+*                   
                                                                      *#***++++*  #########         
                                                                      #***++++*###*###**######      
                                                     *#*########     ##**++*##****************##    
                                                 *********##****### *#**+####****++++++++++++**     
                                                **+++++*++++++*****#*####***+++++++++++**           
                                                      *++++++***####%%%#########**+***              
                                                       ########**####**+**********#####             
                                                    ###**********#**+++*++++++*******#####          
                                                  ###%#****+++###**++***+*+++++++++******##         
                                                 #*****+++++*##***+++*#*++++*++++++++++**###        
                                                ###**++++++##****++++* #*+++*  ***+++*+++***#       
                                               ##**+++**++##***++++**   **+++*       **++++*#       
                                               #**+++*   ####*+++++*    **++++*           **#       
                                               #***     ###**+++++*      #*+++*                     
                                                        ##***+**+*        **+++*                    
                                                        ###*+++*          **++++*                   
    @@@@@@@@@  @@@@@@@@@   @@@@@@@ @@@@@@@@@@@@@@     @@@@@@@@@@@         #*+++*#                   
    @@@@@@@@@  @@@@@@@@@   @@@@@@@ @@@@@@@@@@@@@@@    @@@@@@@@@@@          #*++++                   
    @@@@@@@@@@ @@@@@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@  @@@@@@@@@@@@          #*++++*                  
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@  @@@@@@@@@@@@@         #*++++#                  
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@  @@@@@@@@@@@@@          #*+++*                  
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@@@@@@@@   @@@@@@@@@@@@@          *++++*                  
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@@@@@@@    @@@@@@ @@@@@@         +*+++++*                 
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@@@@@@@@@ @@@@@@@ @@@@@@@         #**++#                  
    @@@@@@@@@@@@@@@@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@ @@@@@@@@@@@@@@@        +*++++*                  
    @@@@@@ @@@@@@@@@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@ @@@@@@@@@@@@@@@        #*++++*                  
    @@@@@@ @@@@@@ @@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@@@@@@@@@@@@@@@@@@       #*****#                  
    @@@@@@ @@@@@@ @@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@@@@@@@@@ @@@@@@@@      #*+++++                   
    @@@@@@  @@@@@ @@@@@@   @@@@@@@ @@@@@@@@ @@@@@@@@@@@@@@   @@@@@@@      **++++*                   
    @@@@@@  @@@@  @@@@@@   @@@@@@   @@@@@@  @@@@@@ @@@@@@@   @@@@@@@      #*++***                   
                                                                                                    

# financial freedom

# Operations / Installation Guide

## 1. Clone the repository
Open your terminal or command prompt and fetch the source code:

```bash
git clone https://gitlab.inf-hsleiden.nl/s1139248/financial-freedom.git
cd financial-freedom
```

## 2. Set up the Virtual Environment
Create an isolated Python environment and activate it:

**Windows:**
```cmd
python -m venv .venv
.venv\Scripts\activate
```

**Unix / macOS:**
```bash
python -m venv .venv
source .venv/bin/activate
```

## 3. Install Dependencies
Install all required libraries and packages:

```bash
pip install -r requirements.txt
```

## 4. Configure Environment Variables
To run the application, you need a `.env` file containing all sensitive configuration settings and secrets. For security reasons, this file is strictly separated from the source code and is not pushed to the GitLab repository.

1. Request a copy of the `.env` file from the current project maintainer.
2. Place the `.env` file inside the `backend` folder of the application.


## 5. Run the Pipeline
Because the web scrapers and vectorizer do not currently operate automatically, they must be triggered manually via the terminal.

Trigger the pipeline for news articles using:

```bash
python backend/vectorizer_pipeline.py
```

Trigger the stock market price scraper using:

```bash
python backend/scrapers/koerslijstscraper.py
```

## 6. Start the Flask Backend
Start the web server to make the API and frontend accessible via http://localhost:5000:

```bash
cd backend/webappbackend
python app.py
```

## Logs
If you need to monitor the application or debug, the logs can be found here:
* **Application logs:** `./backend/logs/app.log` (contains Flask server output) 
* **Pipeline logs:** `./backend/logs/pipeline.log` (contains output from the scraper, vectorizer, and RAG flow) 