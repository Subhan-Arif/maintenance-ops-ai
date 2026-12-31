from maintenanceops.agent.decision import request_agent_decision


complaint = """
A tenant reports a leaking tap in their apartment.

Before responding, retrieve the unit and property details
using the get_unit_details tool.

Do not guess any property or unit information.
"""


if __name__ == "__main__":
    result = request_agent_decision(complaint)

    print("\nGemini response status:", result["status"])
    print("Interaction ID:", result["interaction_id"])

    if result["status"] == "requires_action":
        print("\nFunction calls:")
        for call in result["function_calls"]:
            print(call)

    else:
        print("\nFinal response:")
        print(result["final_response"])