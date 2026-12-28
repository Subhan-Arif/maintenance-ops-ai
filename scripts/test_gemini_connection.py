
from maintenanceops.core.config import settings
from maintenanceops.integrations.gemini import create_gemini_client


def main():
    client = create_gemini_client()

    response = client.interactions.create(
        model=settings.gemini_model,
        input="Reply with exactly these words: MaintenanceOps connection successful.",
    )

    print("Gemini response:")
    print(response.output_text)


if __name__ == "__main__":
    main()
