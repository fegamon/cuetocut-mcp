"""Offline smoke test for the optional browser frame exporter."""
import shutil
import subprocess
import unittest
from pathlib import Path


class Canvas(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Optional JS test needs Node")
    def test_loop_and_names(self):
        script = """
        const assert = require('node:assert/strict');
        const {draw, exportFrames} = require('./canvas/cards.js');
        const ops = [];
        const ctx = new Proxy({}, {
          get: (_,key) => (...params) => ops.push([key,...params])
        });
        const options = {title:'Test', subtitle:'One', accent:'#ffa918', seconds:2};
        draw(ctx, options, 0);
        const first = JSON.stringify(ops);
        ops.length = 0;
        draw(ctx, options, 0);
        assert.equal(JSON.stringify(ops), first);
        ops.length = 0;
        draw(ctx, options, 29);
        assert.notEqual(JSON.stringify(ops), first);
        const canvas = {getContext: () => ctx,
            toBlob: cb => cb({size:42})};
        const files = [];
        const target = {
          async *keys() {},
          async getFileHandle(name) {return {
            createWritable: async () => ({
              write: async () => files.push(name), close: async () => {}
            })
          }}
        };
        (async () => {
          await exportFrames(target, canvas, options, () => {});
          assert.equal(files.length, 60);
          assert.equal(files[0], 'frame-000001.png');
          assert.equal(files[59], 'frame-000060.png');
          target.keys = async function*() {yield 'existing';};
          await assert.rejects(exportFrames(target, canvas, options, () => {}));
          assert.equal(files.length, 60);
        })().catch(e=>{console.error(e);process.exitCode=1;});
        """
        subprocess.run(["node", "-e", script], cwd=Path(__file__).resolve().parents[1], check=True)
