import { Body, Controller, Post, Query, ValidationPipe } from "@nestjs/common";
import { IsString } from "class-validator";

class CreateDto {
  @IsString()
  name!: string;
}

class PlainDto {
  name!: string;
}

@Controller("x")
export class XController {
  @Post("a") a(@Body() dto: CreateDto) { return dto; }                  // DTO with rules + pipe: E1
  @Post("b") b(@Body() dto: PlainDto) { return dto; }                   // DTO without rules: not E1
  @Post("c") c(@Body("appType") appType: string) { return appType; }    // Listing 4: Nest primitive
  @Post("d") d(@Query("n") n: number) { return n; }                     // Nest primitive
}

export const pipe = new ValidationPipe();
