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

load_dotenv()
aws_access_key = os.environ.get("AWS_ACCESS_KEY_ID")
aws_secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY")
aws_session_token = os.environ.get("AWS_SESSION_TOKEN") 
aws_region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"

if not aws_access_key or not aws_secret_key:
    print("Error: AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY) not found.")
    exit(1)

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

output_dir = os.path.join(os.getcwd(), "nm_output")
os.makedirs(output_dir, exist_ok=True)
print(f"Executor will save files to: {output_dir}")

code_executor = LocalCommandLineCodeExecutor(work_dir=output_dir)
executor = CodeExecutorAgent(name="Executor", code_executor=code_executor)

web_surfer = MultimodalWebSurfer(
    name="WebSurfer",
    model_client=client,
    headless=True
)
coder = AssistantAgent(
    name="CoderAgent",
    model_client=client,
    system_message=(
        "You are an expert Python Developer specializing in API Integration and Database Design. "
        "You write clean, standalone scripts using `curl_cffi` and `sqlite3`. "
        "You MUST follow the specific API logic provided in the TASK. "
        "You MUST handle the specific JSON structure described (e.g., 'DRAWER_DETAIL_LIST'). "
        "The first line of every script MUST be '# filename: <name>.py'."
        "Always use `requests.exceptions.RequestException` for error handling."
    )
)

team = MagenticOneGroupChat(
    participants=[executor, web_surfer, coder],
    model_client=client,
    max_turns=50,
)

async def main():
    print("--- New Mexico API Scraper Builder ---")
    print("Please provide the following details:\n")
    
    search_term = input("1. Search Term (e.g., Urban 360): \n> ")
    limit_input = input("2. How many records to scrape? (e.g., 5): \n> ")
    
    try:
        scrape_limit = int(limit_input)
    except:
        print("Invalid limit. Defaulting to 5.")
        scrape_limit = 5
        
    final_script_name = "nm_api_scraper.py"
    TASK = f"""
    **Goal:** Create a Python script named `{final_script_name}` that scrapes New Mexico business data using their **Hidden APIs** and saves it to an SQLite database.

    **Configuration:**
    * **Proxy:** `http://ganeshkama:0a18c7t15l@173.44.128.152:21269` (MUST USE THIS for all requests).
    * **Headers:** Use a standard User-Agent string.
    * **Libraries:** `curl_cffi`, `sqlite3`, `json`, `time`.

    **Step 1: Database Setup (`nm_sos.db`)**
    Create 2 tables if they don't exist:
    1.  `businesses`: 
        * `id` (INTEGER PRIMARY KEY)
        * `nm_id` (TEXT UNIQUE - This is the API 'ID')
        * `record_num` (TEXT)
        * `name` (TEXT)
        * `status` (TEXT)
        * `agent_address` (TEXT - Extracted from 'Agent' field)
        
    2.  `filings`: 
        * `id` (INTEGER PRIMARY KEY)
        * `business_id` (INTEGER - Foreign Key to businesses.id)
        * `filing_type` (TEXT)
        * `filing_date` (TEXT)
        * `filing_num` (TEXT)
        * `UNIQUE(business_id, filing_num)` (Prevent duplicate filings)
    
    **Step 2: The Scraping Logic (API Chain)**
    
    **A. SEARCH (Get the List)**
    * **URL:** `https://enterprise.sos.nm.gov/api/businessEntitySearch/webSearch?SEARCH_VALUE={search_term}&QueryTypeId=2&BusinessRecordTypeId=0&BusinessStatusTypeId=0`
    * **Method:** GET
    * **Logic:** * Parse `response.json()['rows']`. It is a dictionary where keys are IDs.
        * Loop through the items. Limit to {scrape_limit} records.
    * **Extract:** * `nm_id` = The Key (e.g., 515804)
        * `record_num` = value['RECORD_NUM'] (Required for History API)
        * `name` = value['TITLE'][0]
        * `status` = value['BusinessStatusId']

    **B. DETAILS (Get the Address)**
    * **URL:** `https://enterprise.sos.nm.gov/api/FilingDetail/business/{{nm_id}}/false`
    * **Method:** GET
    * **Logic:** * Parse `response.json()['DRAWER_DETAIL_LIST']` (This is a List of Dictionaries).
        * Loop through the list to find the item where `item['LABEL'] == 'Agent'`.
        * The `item['VALUE']` is the **Agent Address**.

    **C. HISTORY (Get the Filings)**
    * **URL:** `https://enterprise.sos.nm.gov/api/History/business/{{record_num}}`
    * **Method:** GET
    * **Logic:** * Parse `response.json()['AMENDMENT_LIST']` (This is a List).
    * **Extract:** * `filing_type` = item['AMENDMENT_TYPE']
        * `filing_date` = item['AMENDMENT_DATE']
        * `filing_num` = item['AMENDMENT_NUM']

    **Step 3: Saving Data (Smart Insert)**
    1.  **Insert Business:** Use `INSERT OR IGNORE INTO businesses...`.
    2.  **Get ID:** Fetch the internal `id` for that business.
    3.  **Insert Filings:** Loop through the extracted filings and `INSERT OR IGNORE INTO filings...` using the business ID.
    4.  Commit changes.
    5.  Print "Saved: [Business Name]" to console.

    **Step 4: Interactive Viewer Function**
    * At the end of the script, verify the data by running a SQL query: `SELECT b.name, count(f.id) FROM businesses b LEFT JOIN filings f ON b.id = f.business_id GROUP BY b.id`.
    * Print the results in a nice table.

    **Execution:**
    * Write the full script to `{final_script_name}`.
    * Run it automatically.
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