/**
 * Validator call model shared by tcprobe_entry.ql. A verbatim copy of the definitions in
 * tcprobe_ext.ql (kept there unchanged so that query's results stay comparable across runs).
 */
import javascript
import TA_model as TA

string validatorModule() {
  result = ["zod", "ajv", "joi", "@hapi/joi", "yup", "superstruct", "io-ts", "typia"]
}

predicate importsValidator(File f, string m) {
  m = validatorModule() and
  (
    exists(ImportDeclaration i | i.getFile() = f and i.getImportedPath().getValue() = m)
    or
    exists(CallExpr r |
      r.getFile() = f and r.getCalleeName() = "require" and r.getArgument(0).getStringValue() = m
    )
  )
}

string validatorMethod(string m) {
  m = "zod" and result = ["parse", "safeParse", "parseAsync", "safeParseAsync"]
  or
  m = "ajv" and result = "validate"
  or
  m = ["joi", "@hapi/joi"] and result = ["validate", "validateAsync", "attempt", "assert"]
  or
  m = "yup" and result = ["validate", "validateSync", "isValid", "isValidSync"]
  or
  m = "superstruct" and result = ["assert", "is", "create", "validate"]
  or
  m = "io-ts" and result = ["decode", "is"]
  or
  m = "typia" and result = ["assert", "is", "validate", "assertEquals", "equals", "validateEquals"]
}

class ValidatorCall extends CallExpr {
  ValidatorCall() {
    exists(string m | importsValidator(this.getFile(), m) |
      this.getCalleeName() = validatorMethod(m) and
      not this.(MethodCallExpr).getReceiver().(VarAccess).getName() = "JSON"
    )
    or
    // ajv compiled validator: const v = ajv.compile(schema); v(data)
    importsValidator(this.getFile(), "ajv") and
    exists(DataFlow::MethodCallNode comp |
      comp.getMethodName() = "compile" and comp.flowsToExpr(this.getCallee())
    )
  }
}

predicate validatorChecked(TA::FunctionParam p) {
  exists(ValidatorCall c |
    p.get_DF_Node().flowsTo(c.getAnArgument().flow()) or
    p.get_DF_Node().getAPropertyRead().flowsTo(c.getAnArgument().flow())
  )
}
