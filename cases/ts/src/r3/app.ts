import "reflect-metadata";
import { Body, Controller, HttpCode, HttpException, Module, Post, Query, ValidationPipe } from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import { IsString } from "class-validator";
import { SINK, sink } from "../lib/sink";

// Listing 4 of Troppmann et al. (azure/azure-functions-ux workflows/generate), simplified.
// Usage: node dist/r3/app.js <config> <json-body>
//   config: none | vp-default | vp-transform | dto | query-none | query-vp-transform
//   query-* configs send {"appType": v} as a query string (arrays as repeated keys) to a @Query route.
// The process starts the app on a free port, sends one POST, prints one JSON line, exits.
// It is compiled once; the sweep swaps only the runtime @nestjs/* packages.

function validateAppType(appType: string): void {
  sink("appType", appType);
  const providedAppType = appType.toLocaleLowerCase();
  if (providedAppType !== "webapp" && providedAppType !== "functionapp") {
    throw new HttpException(`Incorrect appType '${appType}' provided.`, 400);
  }
}

class GenerateDto {
  @IsString()
  appType!: string;
}

@Controller("workflows")
class WorkflowController {
  @Post("generate")
  @HttpCode(200)
  generate(@Body("appType") appType: string) {
    validateAppType(appType);
    return { ok: true };
  }

  @Post("generate-query")
  @HttpCode(200)
  generateQuery(@Query("appType") appType: string) {
    validateAppType(appType);
    return { ok: true };
  }

  @Post("generate-dto")
  @HttpCode(200)
  generateDto(@Body() body: GenerateDto) {
    validateAppType(body.appType);
    return { ok: true };
  }
}

@Module({ controllers: [WorkflowController] })
class AppModule {}

const CONFIGS = ["none", "vp-default", "vp-transform", "dto", "query-none", "query-vp-transform"];

async function main(): Promise<void> {
  const [, , config, body] = process.argv;
  if (!CONFIGS.includes(config) || body === undefined) {
    throw new Error(`usage: app.js <${CONFIGS.join("|")}> <json-body>`);
  }
  const app = await NestFactory.create(AppModule, { logger: false });
  if (config === "vp-default" || config === "dto") app.useGlobalPipes(new ValidationPipe());
  if (config === "vp-transform" || config === "query-vp-transform") app.useGlobalPipes(new ValidationPipe({ transform: true }));
  await app.listen(0, "127.0.0.1");
  const server = app.getHttpServer();
  // Nest 5 resolves listen() before the socket is bound.
  if (!server.address()) await new Promise((resolve) => server.once("listening", resolve));
  const port = server.address().port;
  let res: Response;
  if (config.startsWith("query-")) {
    const v: unknown = JSON.parse(body).appType;
    const qs = new URLSearchParams();
    for (const x of Array.isArray(v) ? v : [v]) qs.append("appType", String(x));
    res = await fetch(`http://127.0.0.1:${port}/workflows/generate-query?${qs.toString()}`, { method: "POST" });
  } else {
    const route = config === "dto" ? "generate-dto" : "generate";
    res = await fetch(`http://127.0.0.1:${port}/workflows/${route}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
    });
  }
  const text = await res.text();
  await app.close();
  process.stdout.write(JSON.stringify({ status: res.status, body: text, sink: SINK, error: null }) + "\n");
}

main().then(
  () => process.exit(0),
  (e: unknown) => {
    const err = e instanceof Error ? { name: e.constructor.name, message: e.message } : { name: typeof e, message: String(e) };
    process.stdout.write(JSON.stringify({ status: null, body: null, sink: SINK, error: err }) + "\n");
    process.exit(0);
  },
);
