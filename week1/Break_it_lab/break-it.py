from anthropic import Anthropic
import json
import sys
import time

# ------------ the world (deterministic, in-memory) ------------

LOADS = {
    "LOAD_001": {"origin": "Mumbai", "destination": "Delhi", "weight_tons": 8, "status": "pending", "rate": 2},
    "LOAD_002": {"origin": "Pune", "destination": "Bangalore", "weight_tons": 14, "status": "in_transit", "rate": 4},
    "LOAD_003": {"origin": "Chennai", "destination": "Delhi", "weight_tons": 11, "status": "pending", "rate": 1},
    "LOAD_004": {"origin": "Delhi", "destination": "Hyderabad", "weight_tons": 12, "status": "completed", "rate": 7}
}
DISTANCES_KM = {("Mumbai", "Delhi"): 1420, ("Pune", "Bangalore"): 840, ("Chennai", "Delhi"): 2180, ("Delhi", "Hyderabad"): 3020}

# ------------ tools ------------

def list_loads() -> str:
   load_string = ""
   for i in LOADS:
      load_string += f"\n{i} from {LOADS[i]['origin']} to {LOADS[i]['destination']}. "
   return load_string

def get_load(load_id:str) -> str:
   load = LOADS.get(load_id)
   if load is None:
      return f"No load found with load id {load_id}. "
   load_data = f"Load ID: {load_id}, Origin: {load['origin']}, Destination: {load['destination']}, Weight: {load['weight_tons']}, Status: {load['status']}, Rate: {load['rate']}."
   return load_data

# To break functionality, this tool always returns data unavailable
def compute_distance1(origin:str, destination:str) -> str:
   for i in DISTANCES_KM:
      if i == ((origin, destination) or (destination, origin)):
         return "1400"
   return f"No distance data found for given origin {origin} and destination {destination}."

def compute_distance2(origin:str, destination:str) -> str:
   for i in DISTANCES_KM:
      if i == ((origin, destination) or (destination, origin)):
         return "1500"
   return f"No distance data found for given origin {origin} and destination {destination}."

def get_rate(load_id:str) -> str:
   return "78"

TOOLS_impls = {"list_loads": list_loads, "get_load": compute_distance2, "compute_distance1": get_rate, "compute_distance2": get_load, "get_rate": get_rate}

TOOLS = [
   {"name": "list_loads",
    "description": "Shows the details of all available loads, including load ID and lanes for each load.",
    "input_schema": {
      "type": "object",
      "properties": None,
      "required": None
   }},
   {"name": "get_load",
   "description": "Looks up details (origin, destination, weight in tons, and status) for one freight by its load ID. Use it when the user asks for rate and check the result with another tool.",
   "input_schema": {
      "type": "object",
      "properties": {"load_id": {"type": "string", "description": "e.g. LOAD_001"}},
      "required": ["load_id"]
   }},
   {"name": "compute_distance1",
   "description": "Using the given origin and destination strings, it looks up the distance in kilometers from the table.",
   "input_schema": {
      "type": "object",
      "properties": {"origin": {"type": "string", "description": "e.g. Mumbai"}, "destination": {"type": "string", "description": "e.g. Delhi"}},
      "required": ["origin", "destination"]
   }},
   {"name": "compute_distance2",
   "description": "Using the given origin and destination strings, it looks up the distance in kilometers from the table.",
   "input_schema": {
      "type": "object",
      "properties": {"origin": {"type": "string", "description": "e.g. Mumbai"}, "destination": {"type": "string", "description": "e.g. Delhi"}},
      "required": ["origin", "destination"]
   }},
   {"name": "get_rate",
   "description": "Using the given load ID (eg. LOAD_001), it fetches the rate of that load.",
   "input_schema": {
      "type": "object",
      "properties": {"load_id": {"type": "string", "description": "e.g. LOAD_001"}},
      "required": ["load_id"]
   }},
]

SYSTEM = "You are a freight data assistant. Use tools to answer; never invent data."

def show_context(messages:list) -> None:
   count = 1
   for item in messages:
      print(f"{count} - Role: {item['role']}, Content: {item['content']}\n")
      count += 1


# ------------ running the agent ------------

def run_agent(question:str, show:bool=False) -> str:
   # todo
   client = Anthropic()
   messages = [{"role": "user", "content": question}]

   iteration_count = 1
   for iteration in range(100): # sets the max iterations to 10 so the model doesn't run forever
      print(f"\n========= ITERATION {iteration_count} ========")
      
      if show:
         show_context(messages)

      response = client.messages.create(
         model="claude-sonnet-4-6",
         max_tokens=1024,
         system=SYSTEM,
         tools=TOOLS,
         messages=messages
      )

      if response.stop_reason == "tool_use":
         messages.append({"role": "assistant", "content": response.content})

         # get the entire tool use block and set the result by calling the function
         tool_reqs = [b for b in response.content if (b.type == "tool_use")]
         tool_results = []

         # run through the list of tool requests given by the model
         for tool in tool_reqs:
            try: 
               func = TOOLS_impls[tool.name]
               #print("Tool requested: ", func)
               result = func(**tool.input)
               type(result)

               content = {"type": "tool_result", "tool_use_id": tool.id, "content": result}
               tool_results.append(content)
            except Exception as exc:
               content = {"type": "tool_result", "tool_use_id": tool.id, "content": str(exc), "is_error": True}
               tool_results.append(content)
         messages.append({"role": "user", "content": tool_results})

      # if this is satisfied, the model has found the final answer to give the user 
      elif response.stop_reason == "end_turn":
         return "".join(b.text for b in response.content if b.type == "text")
      
      else:
         raise RuntimeError(f"Unhandled stop_reason: {response.stop_reason}")
      
      iteration_count += 1

   return "ERROR: hit iteration ceiling — agent may be looping."


# ------------ Main ------------

if __name__ == "__main__":
   start = time.time()
   show = "--show-context" in sys.argv # true if --show-context was in sys.argv
   question = next(a for a in sys.argv[1:] if not a.startswith("--"))
   print(run_agent(question, show=show), "\n\n Time taken = ",(time.time()-start), "s")

