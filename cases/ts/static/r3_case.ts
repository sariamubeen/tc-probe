// Static view of Listing 4: framework parameter binding. The value comes from
// Nest's reflection-based binding, so no `any` is visible to tsc or the linter.
import { Body, Controller, HttpException, Post } from "@nestjs/common";

function validateAppType(appType: string): void {
  const providedAppType = appType.toLocaleLowerCase();
  if (providedAppType !== "webapp" && providedAppType !== "functionapp") {
    throw new HttpException(`Incorrect appType '${appType}' provided.`, 400);
  }
}

@Controller("workflows")
export class WorkflowController {
  @Post("generate")
  generate(@Body("appType") appType: string) { // @boundary
    validateAppType(appType); // @boundary
    return { ok: true };
  }
}
