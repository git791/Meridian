export interface AgentEvent {
    agent: string;
    status: string;
    message?: string;
    data?: {
        meeting_title?: string | null;
        attendees?: string[];
        [key: string]: unknown;
    };
    slots?: any[];
    summary?: any;
}

const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";
export const IS_DEMO = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";
const DEMO_QS = IS_DEMO ? "?demo=true" : "";

export async function uploadAudio(file: File): Promise<string> {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${BACKEND_URL}/api/v1/audio/upload`, {
        method: "POST",
        body: formData,
    });
    if (!response.ok) throw new Error("Failed to upload audio");
    const data = await response.json();
    return data.file_path;
}

export function streamSchedule(
    data: { message: string; audio_file?: string },
    onEvent: (event: AgentEvent) => void,
    onError: () => void
) {
    const controller = new AbortController();
    const baseUrl = BACKEND_URL;

    fetch(`${baseUrl}/api/v1/schedule${DEMO_QS}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
        signal: controller.signal,
    })
        .then(async (response) => {
            if (!response.ok) {
                console.error("Stream Error:", response.status);
                onError();
                return;
            }

            const reader = response.body?.getReader();
            const decoder = new TextDecoder();
            if (!reader) return;

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                const chunk = decoder.decode(value);
                const lines = chunk.split("\n");

                for (const line of lines) {
                    if (line.startsWith("data: ")) {
                        try {
                            const event = JSON.parse(line.replace("data: ", ""));
                            onEvent(event);
                        } catch (e) {
                            console.error("Parse error", e);
                        }
                    }
                }
            }
        })
        .catch((err) => {
            if (err.name !== "AbortError") {
                console.error("Fetch error", err);
                onError();
            }
        });

    return { abort: () => controller.abort() };
}

export async function confirmSlot(
    slot: { start: string; end: string },
    title: string,
    attendees: string[] = []
) {
    const baseUrl = BACKEND_URL;

    const response = await fetch(`${baseUrl}/api/v1/calendar/confirm${DEMO_QS}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            slot,
            title,
            attendees,
        }),
    });

    if (!response.ok) throw new Error("Failed to confirm slot");
    return await response.json();
}

export async function getSummaries() {
    const response = await fetch(`${BACKEND_URL}/api/v1/summaries${DEMO_QS}`);
    if (!response.ok) throw new Error("Failed to fetch summaries");
    return await response.json();
}

export async function getEvents() {
    const response = await fetch(`${BACKEND_URL}/api/v1/events${DEMO_QS}`);
    if (!response.ok) throw new Error("Failed to fetch events");
    return await response.json();
}