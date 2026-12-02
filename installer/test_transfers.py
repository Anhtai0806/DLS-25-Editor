import copy
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'DLS25_Editor'))
import editor
import team_data
import transfers


def fixture(target_size=16):
    teams=bytearray(struct.pack('<III',134300,4,3)+bytes(3*456))
    links=bytearray(struct.pack('<III',134300,2,3)+bytes(3*520))
    catalog={'players':{}}
    def card(pid,keeper=False):
        return {'PID':pid,'PPt':[1],'PGP':0 if keeper else 2,'PSt':[600]*10,'FSt':[0]*10,
                'IRa':7000,'En':12345,'ShN':pid if pid<18 else 1}
    for i,(tid,start,size) in enumerate(((10,100,16),(20,200,target_size),(90,300,16))):
        off=12+456*i;struct.pack_into('<II',teams,off,tid,9 if tid==90 else 0);teams[off+15]=3
        struct.pack_into('<II',links,12+520*i,tid,size)
        roles=[]
        for j in range(size):
            pid=105 if tid==90 and j==5 else start+j
            keeper=j in (0,11);flags=(1 if j<11 else 0)|(2 if j==5 else 0)
            struct.pack_into('<BBHI',links,20+520*i+8*j,j+1,0 if keeper else 11,flags,pid)
            if str(pid) not in catalog['players']:
                catalog['players'][str(pid)]={'name':f'Player {pid}','available':True,'hidden':False,'retired':False,
                    'position':0 if keeper else 11,'position_group':0 if keeper else 2,
                    'native_teams':[tid],'profile':card(pid,keeper)}
        roles=[start+5]*5
        struct.pack_into('<IIIII',teams,off+324,*roles)
    catalog['players']['105']['native_teams']=[90,10]
    owned=[card(pid,pid in (1,12)) for pid in range(1,18)]
    for c in owned:
        catalog['players'][str(c['PID'])]={'name':f'Player {c["PID"]}','available':True,'position':0 if c['PGP']==0 else 11,
            'position_group':c['PGP'],'native_teams':[],'profile':copy.deepcopy(c)}
    profile={'Prf':{'DrT':{'Man':{'LU':list(range(1,18)),'Ro':[2,3,4,5,6],'Frm':3}},
        'PrPs':{'PrPl':owned},'DSPls':{'DSPl':[{'PID':pid,'RPC':7,'Fave':True} for pid in range(1,18)]},
        'Cur':{'Cr':123,'Gm':456},'Car':{'marker':'unchanged'},'Sta':{'Fac':[0,0,1]},
        'TrMP':{'TrMPI':[{'PID':105},{'PID':106}]},'PrEM':{'ScPl':[{'PID':105}],'SRT':999},
        'RcPls':{'RcPl':[{'PID':105}]}}}
    team_catalog={'club_ids':[10,20],'national_ids':[90],'names':{'10':'Alpha','20':'Beta','90':'Nation'}}
    config={'Common':{'Stadium':{'AccomodationBoosts':{'MaxSquadSize':[24,32,64]}}}}
    return profile,catalog,zlib.compress(teams,9),zlib.compress(links,9),team_catalog,config


def move(data,**kwargs):
    p,c,t,l,tc,config=data
    return transfers.move(p,c,t,l,tc,transfers.squad_capacity(p,config),**kwargs)


class TransferTest(unittest.TestCase):
    def test_unnamed_club_in_known_league_is_supported_but_national_team_is_preserved(self):
        data=fixture();data[4]['club_ids']=[10]
        self.assertEqual(transfers.club_ids(data[4],data[2]),{10,20})
        _,cat,_,_,_=move(data,pid=105,source=10,destination=20)
        self.assertEqual(cat['players']['105']['native_teams'],[20,90])
    def test_club_transfer_promotes_source_and_preserves_national_team_and_roles(self):
        data=fixture();original=copy.deepcopy(data)
        p,c,t,l,affected=move(data,pid=105,source=10,destination=20,target_starter=205)
        tables=team_data.read_tables(t,l)
        self.assertEqual(affected,[10,20])
        self.assertNotIn(105,[r['pid'] for r in tables[10]['players']])
        self.assertEqual(tables[10]['players'][5]['pid'],112)
        self.assertEqual(tables[20]['players'][5]['pid'],105)
        self.assertIn(205,[r['pid'] for r in tables[20]['players'][11:]])
        self.assertEqual(c['players']['105']['native_teams'],[20,90])
        raw=zlib.decompress(t)
        self.assertEqual(struct.unpack_from('<IIIII',raw,12+324),(112,)*5)
        self.assertEqual(struct.unpack_from('<IIIII',raw,12+456+324),(105,)*5)
        self.assertEqual(zlib.decompress(l)[12+2*520:],zlib.decompress(data[3])[12+2*520:])
        self.assertEqual(p['Prf']['Cur'],data[0]['Prf']['Cur'])
        self.assertEqual(data,original)

    def test_receive_player_preserves_recovery_stats_and_cleans_other_offers(self):
        data=fixture();p=data[0]
        recovered=copy.deepcopy(data[1]['players']['105']['profile']);recovered.update(PPt=[0],PSt=[900]*10,IRa=8900)
        market=copy.deepcopy(recovered);market.update(PPt=[4],PSt=[700]*10)
        p['Prf']['PrPs']['PrPl'] += [recovered,market]
        p['matchday_pending_signing']=5;p['matchday_repair_pending']={'previous':[],'desired':[]}
        result,cat,t,l,_=move(data,pid=105,source=10,destination=-1,target_starter=5)
        prf=result['Prf'];owned=[c for c in prf['PrPs']['PrPl'] if c['PID']==105]
        self.assertEqual(len(owned),1);self.assertEqual(owned[0]['PPt'],[1])
        self.assertEqual(owned[0]['PSt'],[900]*10);self.assertEqual(owned[0]['IRa'],8900)
        self.assertEqual(prf['DrT']['Man']['LU'][4],105);self.assertEqual(prf['DrT']['Man']['Ro'][3],105)
        self.assertEqual(len(prf['DrT']['Man']['LU']),18)
        self.assertEqual({r['PID'] for r in prf['DSPls']['DSPl']},set(prf['DrT']['Man']['LU']))
        self.assertTrue(result['editor_roster_sync25'])
        self.assertNotIn('matchday_pending_signing',result);self.assertNotIn('matchday_repair_pending',result)
        self.assertEqual(prf['TrMP']['TrMPI'],[{'PID':106}]);self.assertEqual(prf['PrEM']['ScPl'],[])
        self.assertEqual(prf['RcPls']['RcPl'],[]);self.assertEqual(prf['PrEM']['SRT'],0)
        self.assertEqual(cat['players']['105']['native_teams'],[90,10])
        self.assertEqual(zlib.decompress(t),zlib.decompress(data[2]))
        self.assertEqual(zlib.decompress(l),zlib.decompress(data[3]))
        self.assertIn(105,[r['pid'] for r in team_data.read_tables(t,l)[90]['players']])

    def test_transfer_out_replaces_starter_and_does_not_pay_or_create_release_rewards(self):
        data=fixture();result,cat,t,l,_=move(data,pid=5,source=-1,destination=20,target_starter=205)
        prf=result['Prf']
        self.assertEqual(len(prf['DrT']['Man']['LU']),16)
        self.assertEqual(prf['DrT']['Man']['LU'][4],13);self.assertEqual(prf['DrT']['Man']['Ro'][3],13)
        self.assertNotIn(5,[c['PID'] for c in prf['PrPs']['PrPl'] if 1 in c['PPt']])
        self.assertEqual(prf['Cur'],data[0]['Prf']['Cur']);self.assertEqual(prf['Car'],data[0]['Prf']['Car'])
        self.assertEqual(prf['RcPls'],data[0]['Prf']['RcPls'])
        self.assertEqual(team_data.read_tables(t,l)[20]['players'][5]['pid'],5)

    def test_rejects_minimum_squad_last_keeper_full_destination_and_wrong_position(self):
        cases=[]
        data=fixture();data[0]['Prf']['DrT']['Man']['LU'].pop();data[0]['Prf']['PrPs']['PrPl'].pop()
        cases.append((data,dict(pid=5,source=-1,destination=20)))
        data=fixture();data[0]['Prf']['PrPs']['PrPl'][11]['PGP']=2
        cases.append((data,dict(pid=1,source=-1,destination=20)))
        cases.append((fixture(64),dict(pid=105,source=10,destination=20)))
        cases.append((fixture(),dict(pid=100,source=10,destination=20,target_starter=205)))
        data=fixture();data[-1]['Common']['Stadium']['AccomodationBoosts']['MaxSquadSize'][1]=16
        cases.append((data,dict(pid=105,source=10,destination=-1)))
        for data,kwargs in cases:
            with self.subTest(kwargs=kwargs):
                before=copy.deepcopy(data)
                with self.assertRaises(ValueError):move(data,**kwargs)
                self.assertEqual(data,before)

    def test_round_trip_uses_latest_draft_and_keeps_only_one_club(self):
        data=fixture();p,c,t,l,_=move(data,pid=105,source=10,destination=-1)
        result,cat,t,l,_=move((p,c,t,l,data[4],data[5]),pid=105,source=-1,destination=20)
        self.assertEqual(len(result['Prf']['DrT']['Man']['LU']),17)
        self.assertEqual(cat['players']['105']['native_teams'],[20,90])
        tables=team_data.read_tables(t,l)
        self.assertNotIn(105,[r['pid'] for r in tables[10]['players']])
        self.assertEqual(sum(r['pid']==105 for r in tables[20]['players']),1)

    def test_return_to_original_club_keeps_existing_membership_without_duplicate(self):
        data=fixture();p,c,t,l,tc,config=data
        raw=bytearray(zlib.decompress(l));struct.pack_into('<I',raw,20+15*8+4,5)
        result,cat,t,l,_=move((p,c,t,zlib.compress(raw),tc,config),pid=5,source=-1,destination=10)
        rows=team_data.read_tables(t,l)[10]['players']
        self.assertEqual(len(rows),16);self.assertEqual(sum(r['pid']==5 for r in rows),1)
        self.assertNotIn(5,result['Prf']['DrT']['Man']['LU'])

    def test_receive_and_return_preserves_original_slot_shirt_and_roles(self):
        data=fixture()
        p,c,t,l,affected=move(data,pid=105,source=10,destination=-1)
        self.assertEqual(affected,[])
        result,cat,t,l,affected=move((p,c,t,l,data[4],data[5]),pid=105,source=-1,destination=10)
        self.assertEqual(affected,[])
        self.assertEqual(zlib.decompress(t),zlib.decompress(data[2]))
        self.assertEqual(zlib.decompress(l),zlib.decompress(data[3]))
        self.assertEqual(cat['players']['105']['native_teams'],[10,90])
        self.assertNotIn(105,result['Prf']['DrT']['Man']['LU'])

    def test_return_club_follows_latest_explicit_transfer(self):
        data=fixture()
        p,c,t,l,_=move(data,pid=105,source=10,destination=20,target_starter=205)
        p,c,t,l,affected=move((p,c,t,l,data[4],data[5]),pid=105,source=20,destination=-1)
        self.assertEqual(affected,[])
        self.assertEqual(c['players']['105']['native_teams'],[20,90])
        tables=team_data.read_tables(t,l)
        self.assertNotIn(105,[r['pid'] for r in tables[10]['players']])
        self.assertEqual(tables[20]['players'][5]['pid'],105)


class TransferUiTest(unittest.TestCase):
    def setUp(self):
        self.data=fixture();p,c,t,l,tc,config=self.data
        self.app=app=editor.App();app.withdraw()
        app.profile=p;app.loaded_profile=p;app.catalog=c;app.loaded_catalog=c;app.config=config
        app.native_team_blob=t;app.native_links_blob=l;app.native_teams=team_data.read_tables(t,l);app.team_catalog=tc
        raw=bytearray(struct.pack('<III',134300,10,len(c['players']))+bytes(200*len(c['players'])))
        for i,pid in enumerate(map(int,c['players'])):
            off=12+200*i;struct.pack_into('<H',raw,off+112,pid)
            editor.set_name(raw,off,32,'Player');editor.set_name(raw,off+32,48,str(pid))
        app.raw,app.offsets=editor.parse_table(zlib.compress(raw,9))
        app.refresh_transfer_teams();app.update()

    def tearDown(self):self.app.destroy()

    def select(self,pid=105,source=10,destination=-1,starter=5):
        app=self.app
        app.transfer_source.current(app.transfer_source_ids.index(source));app.refresh_transfer_players()
        app.transfer_players.selection_set(app.transfer_player_ids.index(pid))
        app.transfer_destination.current(app.transfer_destination_ids.index(destination));app.refresh_transfer_choices()
        app.transfer_placement.current(app.transfer_placement_ids.index(starter))

    def test_drafts_update_rosters_and_can_be_discarded_without_mutating_loaded_data(self):
        app=self.app;original=copy.deepcopy(self.data)
        self.select();app.stage_transfer()
        self.assertIn(105,app.profile['Prf']['DrT']['Man']['LU'])
        self.assertNotIn(105,app.loaded_profile['Prf']['DrT']['Man']['LU'])
        self.assertEqual(app.transfer_pending.size(),1);self.assertEqual(len(app.transfer_drafts),1)
        with mock.patch.object(editor.messagebox,'askyesno',return_value=True):app.discard_changes()
        self.assertEqual(app.profile,original[0]);self.assertEqual(app.catalog,original[1])
        self.assertEqual(app.transfer_drafts,[]);self.assertIsNone(app.draft_links_blob)

    def test_every_transfer_dropdown_ignores_mouse_wheel(self):
        self.select()
        for combo in (self.app.transfer_source,self.app.transfer_destination,self.app.transfer_replacement,self.app.transfer_placement):
            with self.subTest(combo=combo):
                if len(combo['values'])>1:combo.current(1)
                before=combo.get()
                for delta in (120,-120,240,-240):
                    combo.event_generate('<MouseWheel>',delta=delta);self.app.update()
                    self.assertEqual(combo.get(),before)

    def test_second_transfer_uses_first_draft(self):
        app=self.app;self.select();app.stage_transfer()
        self.select(pid=105,source=-1,destination=20,starter=205);app.stage_transfer()
        self.assertEqual(app.transfer_pending.size(),2)
        self.assertNotIn(105,app.profile['Prf']['DrT']['Man']['LU'])
        self.assertIn(105,[r['pid'] for r in app.native_teams[20]['players']])

    def test_receive_explains_return_club_and_no_club_case(self):
        app=self.app;self.select(source=None)
        self.assertIn('trở về khi Release',app.transfer_details.get())
        self.assertEqual(app.transfer_replacement_ids,[None])
        app.native_teams[10]['players']=[row for row in app.native_teams[10]['players'] if row['pid']!=105]
        app.refresh_transfer_choices()
        self.assertIn('chưa có CLB',app.transfer_details.get())

    def test_failed_stage_preserves_loaded_state_and_pending_transfers(self):
        app=self.app;self.select()
        app.config['Common']['Stadium']['AccomodationBoosts']['MaxSquadSize'][1]=16
        before=copy.deepcopy(app.profile)
        with mock.patch.object(editor.messagebox,'showerror') as error:app.stage_transfer()
        self.assertTrue(error.called);self.assertEqual(app.profile,before)
        self.assertEqual(app.transfer_drafts,[]);self.assertIsNone(app.draft_links_blob)

    def test_apply_backs_up_original_state_and_rolls_back_all_files_on_write_failure(self):
        app=self.app;self.select();app.stage_transfer()
        base_profile,base_catalog,base_teams,base_links,tc,_=self.data
        original_players=zlib.compress(app.raw,9)
        files={editor.PROFILE:json.dumps(base_profile).encode(),'files/players.dat':original_players,
               'files/teams.dat':base_teams,'files/teamplayerlinks.dat':base_links}
        original_files=copy.deepcopy(files)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);apk=root/'original.apk';signed=root/'signed.apk';signed.write_bytes(b'signed')
            with zipfile.ZipFile(apk,'w') as archive:
                archive.writestr(editor.CATALOG,json.dumps(base_catalog));archive.writestr(editor.TEAMS,json.dumps(tc))
                archive.writestr(editor.commentary.LIBRARY,b'library');archive.writestr('classes5.dex',b'dex')
            app.serial='test';app.native_library=b'library'
            app.run=lambda work,message:work()
            failed=False
            def write(serial,path,data):
                nonlocal failed
                if path=='files/teamplayerlinks.dat' and not failed:
                    failed=True;raise OSError('simulated link write failure')
                files[path]=data
            with mock.patch.object(editor,'ROOT',root),mock.patch.object(editor,'device',return_value='test'), \
                 mock.patch.object(editor,'signing_tools'),mock.patch.object(editor,'ensure_apk',return_value=apk), \
                 mock.patch.object(editor,'read_private',side_effect=lambda serial,path:files[path]), \
                 mock.patch.object(editor,'write_private',side_effect=write),mock.patch.object(editor,'adb') as adb, \
                 mock.patch.object(editor.roster_sync_patch,'patch_dex',return_value=b'patched'), \
                 mock.patch.object(editor.owned_players_patch,'patch_library',return_value=b'owned-filter') as owned_filter, \
                 mock.patch.object(editor,'rebuild',return_value=signed) as rebuild:
                stale=copy.deepcopy(base_profile);stale['Prf']['Cur']['Cr']+=1
                files[editor.PROFILE]=json.dumps(stale).encode()
                with self.assertRaises(ValueError):app.apply()
                self.assertFalse(failed)
                files[editor.PROFILE]=original_files[editor.PROFILE]
                with self.assertRaises(OSError):app.apply()
                self.assertEqual(files,original_files)
                assets=rebuild.call_args.kwargs['extra_assets']
                self.assertEqual(assets[editor.TEAM_LINKS],app.draft_links_blob)
                self.assertEqual(assets[editor.NATIVE_TEAMS],app.draft_team_blob)
                self.assertIn('classes5.dex',assets)
                owned_filter.assert_called_once_with(b'library')
                self.assertEqual(rebuild.call_args.kwargs['native_library'],b'owned-filter')
                self.assertEqual(sum(call.args[1:3]==('install','-r') for call in adb.call_args_list),2)
                backup=next((root/'backups').iterdir())
                self.assertEqual((backup/'profile.json').read_bytes(),original_files[editor.PROFILE])
                self.assertEqual((backup/'teamplayerlinks.dat').read_bytes(),base_links)
                app.apply()
                committed=json.loads(files[editor.PROFILE])
                self.assertIn(105,committed['Prf']['DrT']['Man']['LU'])
                self.assertEqual(files['files/teamplayerlinks.dat'],assets[editor.TEAM_LINKS])
                self.assertEqual(app.loaded_profile,committed)
                with mock.patch.object(editor.messagebox,'showinfo'):app.done('Đã áp dụng thử nghiệm',None)
                self.assertEqual(app.transfer_drafts,[])


if __name__=='__main__':unittest.main()
