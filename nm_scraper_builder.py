import asyncio
import os
from autogen_agentchat.agents import (
    AssistantAgent,
    CodeExecutorAgent,
)
from autogen_agentchat.teams import MagenticOneGroupChat
from autogen_ext.models.anthropic import AnthropicBedrockChatCompletionClient, BedrockInfo
from autogen_core.models import ModelInfo
from autogen_ext.agents.web_surfer import MultimodalWebSurfer
from autogen_ext.code_executors.local import LocalCommandLineCodeExecutor
from autogen_agentchat.messages import TextMessage
from dotenv import load_dotenv

# 1. LOAD CREDENTIALS
load_dotenv()
aws_access_key = os.environ.get("AWS_ACCESS_KEY_ID")
aws_secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY")
aws_session_token = os.environ.get("AWS_SESSION_TOKEN") 
aws_region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"

if not aws_access_key or not aws_secret_key:
    print("Error: AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY) not found.")
    exit(1)

# 2. CONFIGURE AI MODEL
model_id = "anthropic.claude-3-5-sonnet-20240620-v1:0"
client = AnthropicBedrockChatCompletionClient(
    model=model_id,
    timeout_seconds=300,
    model_info=ModelInfo(
        vision=True,
        function_calling=True,
        json_output=False,
        family="claude-3-sonnet",
        structured_output=False
    ),
    bedrock_info=BedrockInfo(
        aws_access_key=aws_access_key,
        aws_secret_key=aws_secret_key,
        aws_session_token=aws_session_token,
        aws_region=aws_region
    ),
)

print("Configuring AutoGen agent team...")

# 3. SETUP WORKSPACE
output_dir = os.path.join(os.getcwd(), "nm_output")
os.makedirs(output_dir, exist_ok=True)
print(f"Executor will save files to: {output_dir}")

# --- FIX IS HERE: INCREASED TIMEOUT TO 600 SECONDS (10 Minutes) ---
code_executor = LocalCommandLineCodeExecutor(work_dir=output_dir, timeout=600)
executor = CodeExecutorAgent(name="Executor", code_executor=code_executor)

web_surfer = MultimodalWebSurfer(
    name="WebSurfer",
    model_client=client,
    headless=True
)

# 4. CONFIGURE THE BUILDER AGENT
coder = AssistantAgent(
    name="CoderAgent",
    model_client=client,
    system_message=(
        "You are an expert Python Developer. "
        "You write clean, robust scripts using `curl_cffi` and `sqlite3`. "
        "You must follow the EXACT API Key definitions provided. Do not guess JSON keys. "
        "You must handle HTTP 500 errors gracefully by skipping the bad record."
    )
)

team = MagenticOneGroupChat(
    participants=[executor, web_surfer, coder],
    model_client=client,
    max_turns=50,
)

async def main():
    print("--- New Mexico API Scraper Builder (High Timeout Edition) ---")
    print("Please provide the following details:\n")
    
    search_term = input("1. Search Term (e.g., amazon): \n> ")
    limit_input = input("2. How many records to scrape? (e.g., 60): \n> ")
    
    try:
        scrape_limit = int(limit_input)
    except:
        scrape_limit = 60
        
    final_script_name = "nm_api_scraper.py"

    # --- 5. THE MASTER PLAN ---
    TASK = f"""
    **Goal:** Create a Python script named `{final_script_name}` that scrapes New Mexico business data via API.

    **Configuration:**
    * **Proxy:** `http://ganeshkama:0a18c7t15l@173.44.128.152:21269`
    * **Headers:** User-Agent: Mozilla/5.0...
    * **Libraries:** `curl_cffi`, `sqlite3`, `json`, `time`, `sys`.

    **Step 1: Database Setup (`nm_sos.db`)**
    Create tables if not exist:
    1. `businesses` (id INTEGER PRIMARY KEY, nm_id TEXT UNIQUE, record_num TEXT, name TEXT, status TEXT, agent_address TEXT).
    2. `filings` (id INTEGER PRIMARY KEY, business_id INTEGER, filing_type TEXT, filing_date TEXT, filing_num TEXT, UNIQUE(business_id, filing_num)).

    **Step 2: Scraping Logic**
    
    **A. SEARCH (Get the List)**
    * URL: `https://enterprise.sos.nm.gov/api/businessEntitySearch/webSearch?SEARCH_VALUE={search_term}&QueryTypeId=2&BusinessRecordTypeId=0&BusinessStatusTypeId=0`
    * **CRITICAL JSON MAPPING:** * The API returns `rows` as a DICTIONARY. You MUST convert it: `list(response.json()['rows'].values())`.
        * The keys inside each item are **EXACTLY**:
            * `ID` (The NM ID)
            * `RECORD_NUM` (The Record Number)
            * `TITLE` (A LIST containing the name. Use `item['TITLE'][0]`)
            * `BusinessStatusId` (The Status)
        * **DO NOT use 'ENTITY_NAME' or 'BusinessName'.**
    * Slice list to first {scrape_limit} items.

    **B. THE LOOP (Fault Tolerant)**
    * Loop through the businesses.
    * **Wrap the ENTIRE process for ONE business in a `try...except Exception` block.**
        * If an error occurs (like 500 Server Error, Timeout, or KeyError):
            1. Print `❌ Error processing [Name]: [Error] -> SKIPPING`
            2. `continue` (Go to the next business immediately).
    
    * **Inside the try block:**
        1. Check if `nm_id` exists in DB. If yes, `continue` (Resume logic).
        2. Call Detail API: `https://enterprise.sos.nm.gov/api/FilingDetail/business/{{ID}}/false`.
           * Loop through `DRAWER_DETAIL_LIST`. Find item where `LABEL` is 'Agent'. Get `VALUE`.
        3. Call History API: `https://enterprise.sos.nm.gov/api/History/business/{{RECORD_NUM}}`.
           * Get `AMENDMENT_LIST`.
        4. Save to DB (`INSERT OR IGNORE`).
        5. Print `✅ Saved: [Name]`.
        6. `time.sleep(0.5)`

    **Step 3: Viewer**
    * Run query: `SELECT b.name, count(f.id) FROM businesses b LEFT JOIN filings f ON b.id = f.business_id GROUP BY b.id`.
    * Print results.

    **Execution:**
    * Write `{final_script_name}`.
    * Run it.
    """

    print(f"\n--- Starting AutoGen Team ---")
    stream = team.run_stream(task=TASK)
    print("\n--- Agent Conversation Log ---")

    async for message in stream:
        if isinstance(message, TextMessage):
            print(f"[{message.source}]: {message.content}\n")

    print("--- Task Finished ---")
    print(f"Run your new API scraper: python3 nm_output/{final_script_name}")
    print("Check the database: nm_output/nm_sos.db")

    await web_surfer.close()

if __name__ == "__main__":
    if os.name == 'nt':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())