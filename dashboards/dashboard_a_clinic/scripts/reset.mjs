const baseUrl = (process.env.BASE_URL || 'http://localhost:3001').replace(/\/+$/, '');

try {
  const response = await fetch(`${baseUrl}/api/reset`, { method: 'POST' });
  if (!response.ok) {
    const body = await response.text();
    console.error(`Reset failed: HTTP ${response.status} ${body}`.trim());
    process.exitCode = 1;
  } else {
    console.log(await response.text());
  }
} catch (error) {
  console.error(`Reset failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 1;
}
