"use strict";

// Carrega os módulos JavaScript da ilha no Node.js.
// A diretiva ".pragma library" é exclusiva do QML e é removida antes da avaliação.
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ISLAND = path.resolve(__dirname, "..", "..");

const libraries = new Map();

function loadLibrary(relativePath) {
    const key = path.normalize(relativePath);
    if (libraries.has(key))
        return libraries.get(key);
    let source = fs.readFileSync(path.join(ISLAND, relativePath), "utf8").replace(/^\s*\.pragma\s+library\s*$/m, "");
    const context = { console, Date, Math, JSON, Number, String, isFinite };
    libraries.set(key, context);
    const directory = path.dirname(path.join(ISLAND, relativePath));
    source = source.replace(/^\s*\.import\s+"([^"]+)"\s+as\s+(\w+)\s*$/gm, (match, target, alias) => {
        const imported = path.relative(ISLAND, path.resolve(directory, target));
        context[alias] = loadLibrary(imported);
        return "";
    });
    vm.createContext(context);
    vm.runInContext(source, context, { filename: relativePath });
    return context;
}

let passed = 0;
let failed = 0;
const failures = [];

function check(name, condition, detail) {
    if (condition) {
        passed += 1;
        console.log(`PASS ${name}`);
    } else {
        failed += 1;
        failures.push(name);
        console.log(`FAIL ${name}${detail !== undefined ? " — " + JSON.stringify(detail) : ""}`);
    }
}

function equal(name, actual, expected) {
    check(name, Object.is(actual, expected) || JSON.stringify(actual) === JSON.stringify(expected), { actual, expected });
}

function summary(suite) {
    console.log(`RESULT ${suite}: ${passed} passed, ${failed} failed`);
    if (failed > 0)
        process.exitCode = 1;
}

module.exports = { loadLibrary, check, equal, summary, ISLAND };
