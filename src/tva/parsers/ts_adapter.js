// TypeScript and JavaScript facts, using the project's own compiler.
// One JSON request on each input line, one JSON answer on each output line.
"use strict";
const path = require("path");
const readline = require("readline");

function analyze(request) {
  const ts = require(request.typescript);
  const root = request.root;
  const files = new Set(request.paths);
  const contents = new Map(Object.entries({ ...request.configs, ...request.parse }));
  const dirs = new Set([""]);
  for (const file of files) {
    const parts = file.split("/");
    for (let i = 1; i < parts.length; i++) dirs.add(parts.slice(0, i).join("/"));
  }

  const rel = (abs) => path.relative(root, abs).split(path.sep).join("/");
  const inModules = (abs) => abs.split(/[\\/]/).includes("node_modules");
  // answers come from the tree being checked, not from the disk (except packages)
  const host = {
    useCaseSensitiveFileNames: true,
    fileExists: (a) => (inModules(a) ? ts.sys.fileExists(a) : files.has(rel(a))),
    readFile: (a) => (inModules(a) ? ts.sys.readFile(a) : contents.get(rel(a))),
    directoryExists: (a) => (inModules(a) ? ts.sys.directoryExists(a) : dirs.has(rel(a))),
    readDirectory: () => [],
    getDirectories: () => [],
    realpath: (a) => a,
    getCurrentDirectory: () => root,
  };

  const configOptions = (abs) => {
    const raw = ts.readConfigFile(abs, host.readFile).config || {};
    const options = ts.parseJsonConfigFileContent(
      { ...raw, include: [], files: [], references: [] }, host, path.dirname(abs), undefined, abs).options;
    return { raw, options };
  };

  const byFolder = new Map();
  function optionsFor(folder) {
    if (byFolder.has(folder)) return byFolder.get(folder);
    const name = ["tsconfig.json", "jsconfig.json"]
      .map((n) => (folder ? `${folder}/${n}` : n)).find((p) => files.has(p));
    let options;
    if (name) {
      const abs = path.join(root, name);
      const { raw, options: own } = configOptions(abs);
      options = own;
      // a "solution" tsconfig keeps its path aliases in a referenced file
      for (const ref of options.paths ? [] : raw.references || []) {
        let target = path.resolve(path.dirname(abs), ref.path);
        if (!target.endsWith(".json")) target = path.join(target, "tsconfig.json");
        if (!host.fileExists(target)) continue;
        const other = configOptions(target).options;
        if (other.paths) {
          options = { ...options, paths: other.paths, baseUrl: other.baseUrl, pathsBasePath: other.pathsBasePath };
          break;
        }
      }
    } else if (folder) {
      options = optionsFor(folder.includes("/") ? folder.slice(0, folder.lastIndexOf("/")) : "");
    } else {
      options = {};
    }
    byFolder.set(folder, options);
    return options;
  }

  const out = {};
  for (const [file, text] of Object.entries(request.parse)) {
    const folder = file.includes("/") ? file.slice(0, file.lastIndexOf("/")) : "";
    const options = {
      ...optionsFor(folder),
      allowJs: true,
      resolveJsonModule: true,
      module: ts.ModuleKind.ESNext,
      moduleResolution: ts.ModuleResolutionKind.Bundler || ts.ModuleResolutionKind.NodeJs,
    };
    const resolve = (specifier) => {
      const found = ts.resolveModuleName(specifier, path.join(root, file), options, host).resolvedModule;
      if (!found || inModules(found.resolvedFileName)) return null;
      const target = rel(found.resolvedFileName);
      return files.has(target) && target !== file ? target : null;
    };
    const source = ts.createSourceFile(path.join(root, file), text, ts.ScriptTarget.Latest, true);
    out[file] = source.parseDiagnostics && source.parseDiagnostics.length
      ? { broken: true }
      : facts(ts, source, file, resolve);
  }
  return out;
}

function facts(ts, source, file, resolve) {
  const imports = [];
  const classes = [];
  const calls = [];
  const definitions = [];
  const reexports = [];
  const bindings = new Map(); // local name -> {target, original, namespace}
  const lineOf = (node) => source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1;
  const oneLine = (node) => lineOf(node) === source.getLineAndCharacterOfPosition(node.end).line + 1;

  const literal = (node) => (node && ts.isStringLiteralLike(node) ? node.text : null);
  const addImport = (specifier, node) => {
    const target = specifier === null ? null : resolve(specifier);
    if (target) imports.push({ target, line: lineOf(node) });
    return target;
  };

  // names this file imports or passes on
  for (const statement of source.statements) {
    if (ts.isImportDeclaration(statement) && statement.importClause) {
      const target = resolve(statement.moduleSpecifier.text);
      const clause = statement.importClause;
      if (!target) continue;
      if (clause.name) bindings.set(clause.name.text, { target, original: "default" });
      if (clause.namedBindings) {
        if (ts.isNamespaceImport(clause.namedBindings)) {
          bindings.set(clause.namedBindings.name.text, { target, namespace: true });
        } else {
          for (const e of clause.namedBindings.elements) {
            bindings.set(e.name.text, { target, original: (e.propertyName || e.name).text });
          }
        }
      }
    }
  }
  const pass = (name, binding) => {
    if (binding && !binding.namespace) reexports.push({ name, target: binding.target, original: binding.original });
  };
  let defaultName = null;
  for (const statement of source.statements) {
    if (ts.isExportDeclaration(statement)) {
      const specifier = literal(statement.moduleSpecifier);
      const target = specifier === null ? null : resolve(specifier);
      if (!statement.exportClause) {
        if (target) reexports.push({ name: "*", target, original: "*" });
      } else if (ts.isNamedExports(statement.exportClause)) {
        for (const e of statement.exportClause.elements) {
          const original = (e.propertyName || e.name).text;
          if (specifier === null) pass(e.name.text, bindings.get(original));
          else if (target) reexports.push({ name: e.name.text, target, original });
        }
      }
    } else if (ts.isExportAssignment(statement) && ts.isIdentifier(statement.expression)) {
      defaultName = statement.expression.text;
      pass("default", bindings.get(defaultName));
    }
  }

  const localClasses = new Set(
    source.statements.filter((s) => ts.isClassDeclaration(s) && s.name).map((s) => s.name.text));
  const parentOf = (expression) => {
    if (ts.isPropertyAccessExpression(expression)) {
      const binding = bindings.get(expression.expression.getText(source));
      return { name: expression.name.text, path: binding ? binding.target : null };
    }
    const local = expression.getText(source);
    if (localClasses.has(local)) return { name: local, path: file };
    const binding = bindings.get(local);
    if (!binding) return { name: local, path: null };
    const isDefault = binding.original === "default";
    return { name: isDefault ? local : binding.original, path: binding.target, lookup: isDefault ? "default" : null };
  };

  for (const statement of source.statements) {
    if (!ts.isClassDeclaration(statement)) continue;
    const modifiers = statement.modifiers || [];
    const name = statement.name ? statement.name.text : "default";
    const parents = [];
    for (const clause of statement.heritageClauses || []) {
      for (const type of clause.types) parents.push(parentOf(type.expression));
    }
    classes.push({
      name,
      line: lineOf(statement.name || statement),
      parents,
      default: name === defaultName || modifiers.some((m) => m.kind === ts.SyntaxKind.DefaultKeyword),
    });
  }

  function define(name, statement, body) {
    const comments = ts.getLeadingCommentRanges(source.text, statement.getFullStart()) || [];
    let single = true;
    if (body && ts.isBlock(body)) single = body.statements.length <= 1 && body.statements.every(oneLine);
    else if (body && Array.isArray(body)) single = body.length <= 1 && body.every(oneLine);
    else if (body) single = oneLine(body);
    definitions.push({
      name,
      line: lineOf(statement),
      has_comment: comments.length > 0,
      has_docstring: comments.some((c) => source.text.startsWith("/**", c.pos)),
      one_liner: single,
    });
  }

  const isFunctionValue = (node) => node && (ts.isArrowFunction(node) || ts.isFunctionExpression(node));

  function walk(node, scope, fn, inTry) {
    let named = null; // [name, statement, body] when this node defines something
    if (ts.isFunctionDeclaration(node) && node.body) named = [node.name ? node.name.text : "default", node, node.body];
    else if (ts.isClassDeclaration(node)) named = [node.name ? node.name.text : "default", node, Array.from(node.members)];
    else if (ts.isMethodDeclaration(node) && node.body) named = [node.name.getText(source), node, node.body];
    else if (ts.isVariableDeclaration(node) && isFunctionValue(node.initializer)) {
      named = [node.name.getText(source), node.parent.parent, node.initializer.body];
    } else if (ts.isPropertyDeclaration(node) && isFunctionValue(node.initializer)) {
      named = [node.name.getText(source), node, node.initializer.body];
    }
    if (named) {
      scope = scope.concat(named[0]);
      define(scope.join("."), named[1], named[2]);
      if (!ts.isClassDeclaration(node)) {
        fn = scope.join(".");
        inTry = false; // a try outside does not protect a later call
      }
    }

    if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
      const callee = node.expression.getText(source).replace(/\s+/g, "").replace(/\?\./g, ".");
      calls.push({ name: callee, line: lineOf(node), in_try: inTry, function: fn });
      const argument = node.arguments && node.arguments.length === 1 ? literal(node.arguments[0]) : null;
      if (node.expression.kind === ts.SyntaxKind.ImportKeyword || callee === "require") addImport(argument, node);
    } else if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier) {
      addImport(literal(node.moduleSpecifier), node);
    } else if (ts.isImportEqualsDeclaration(node) && ts.isExternalModuleReference(node.moduleReference)) {
      addImport(literal(node.moduleReference.expression), node);
    } else if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument)) {
      addImport(literal(node.argument.literal), node);
    }

    ts.forEachChild(node, (child) =>
      walk(child, scope, fn, inTry || (ts.isTryStatement(node) && child === node.tryBlock)));
  }
  walk(source, [], "", false);

  return { imports, classes, calls, definitions, reexports };
}

readline.createInterface({ input: process.stdin, crlfDelay: Infinity }).on("line", (line) => {
  let answer;
  try {
    answer = { files: analyze(JSON.parse(line)) };
  } catch (error) {
    answer = { error: String((error && error.message) || error) };
  }
  process.stdout.write(JSON.stringify(answer) + "\n");
});
