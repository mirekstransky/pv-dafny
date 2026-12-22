// Odkupné - převedeno z ODKUP.BAS
// 03/2005 JK  nová TUM od 2004
// 02/2007 JK  akce KZ2
// 11/2010 PH  tarif DP
// 01/2013 PH  TUM 1,9
// 06/2014 LV  daň podle metodiky
using System.Globalization;

namespace OdkupneLib;

public class OdkupneVstup
{
    public string Tarif = "";
    public int Vek;             // vstupní
    public int PojDoba;
    public int RokPoc, MesPoc;
    public int RokSt, MesSt;
    public decimal Poj;         // roční, u JP jednorázové
    public decimal PC;
    public decimal Pujcka;
}

public class OdkupneVystup
{
    public decimal Odkupne;
    public decimal Poplatek;
    public decimal Dan;
}

public class clsOdkupne
{
    private readonly string sCesta;
    private readonly int[] aQ = new int[101];

    public clsOdkupne(string cesta)
    {
        sCesta = cesta;
        foreach (var r in File.ReadAllLines(Path.Combine(cesta, "umrtnostni-tabulka-ilustrativni.csv")).Skip(1))
        {
            if (r.Trim() == "") continue;
            var p = r.Split(';');
            aQ[int.Parse(p[0])] = int.Parse(p[1]);
        }
    }

    public OdkupneVystup Vypocet(OdkupneVstup v)
    {
        int nMes, nR, nZb, i, nTar;
        double dKap, dKapP, dP, dRiz, dUrok, dStp, dNakl;
        double dAlfa = 0, dBeta = 0;
        string sKat;
        decimal mOdk, mPopl, mDan;

        if (v.MesPoc < 1 || v.MesPoc > 12 || v.MesSt < 1 || v.MesSt > 12) throw new Exception("Chybný měsíc");
        if (v.RokPoc < 1995) throw new Exception("Smlouvy před 1995 řeší starý systém");
        nMes = (v.RokSt - v.RokPoc) * 12 + v.MesSt - v.MesPoc;
        if (nMes < 0) throw new Exception("Storno před počátkem");
        nR = nMes / 12;
        nZb = nMes - nR * 12;
        if (v.Vek < 15 || v.PojDoba < 5 || v.Vek + v.PojDoba > 80) throw new Exception("Chybný věk nebo doba");
        if (nR >= v.PojDoba) throw new Exception("Pojištění už skončilo");
        if (v.Poj <= 0 || v.PC <= 0 || v.Pujcka < 0) throw new Exception("Chybná částka");

        if (v.Tarif == "KZ1") { nTar = 1; sKat = "SMISENE-A"; }
        else if (v.Tarif == "KZ2") { nTar = 2; sKat = "SMISENE-C"; }
        else if (v.Tarif == "DP") { nTar = 3; sKat = "SMISENE-B"; }
        else if (v.Tarif == "JP") { nTar = 4; sKat = "BEZ-NAKLADU"; }
        else throw new Exception("Neznámý tarif " + v.Tarif);
        if (nTar == 3 && v.RokPoc < 2011) throw new Exception("DP až od 2011");
        if (nTar == 3 && v.Pujcka > 0) throw new Exception("Na DP nelze půjčku");

        // náklady z katalogu
        foreach (var r in File.ReadAllLines(Path.Combine(sCesta, "katalog-nakladu.csv")))
        {
            var p = r.Split(';');
            if (p[0] == sKat)
            {
                dAlfa = double.Parse(p[1], CultureInfo.InvariantCulture) / 10000;
                dBeta = double.Parse(p[2], CultureInfo.InvariantCulture) / 10000;
            }
        }

        // TUM
        dUrok = 0.04;
        if (v.RokPoc >= 2004) dUrok = 0.024;
        if (nTar == 1 && v.RokPoc == 2004 && v.MesPoc <= 6) dUrok = 0.04;   // dobíhaly staré návrhy
        if (v.RokPoc >= 2013) dUrok = 0.019;

        dP = (double)v.Poj;
        dKap = 0; dKapP = 0;
        if (nTar == 4) dKap = dP;
        for (i = 0; i <= nR; i++)
        {
            dKapP = dKap;
            if (nTar != 4) dKap = dKap + dP * (1 - dBeta);
            if (nTar != 3)      // DP nemá riziko
            {
                dRiz = (double)v.PC - dKap;
                if (dRiz < 0) dRiz = 0;
                dKap = dKap - dRiz * aQ[v.Vek + i] / 100000;
            }
            dKap = dKap * (1 + dUrok);
        }
        // rozpracovaný rok
        dKap = dKapP + (dKap - dKapP) * (nZb / 3 * 0.25);

        // nesplacené poř. náklady, 60 měs.
        dNakl = 0;
        if (nMes < 60)
        {
            dNakl = dAlfa * dP * (v.PojDoba > 25 ? 25 : v.PojDoba);
            dNakl = dNakl * (60 - nMes) / 60;
        }
        dKap = dKap - dNakl;
        if (dKap < 0) dKap = 0;

        // storno poplatek
        dStp = 1;
        if (nTar <= 2)
        {
            if (nR >= 2 && nR < 5) dStp = 0.3;
            else if (nR >= 5 && nR < 10) dStp = 0.15 - (nR - 5) * 0.02;
            else if (nR > 10) dStp = 0;
            if (nTar == 2 && v.RokPoc == 2007 && v.MesPoc < 4) dStp = dStp / 2;   // akce
        }
        else if (nTar == 3)
        {
            if (nR >= 3) dStp = 0.1;
            if (nR >= 8) dStp = 0.02;
        }
        else
        {
            dStp = 0.05;
            if (nR > 0) dStp = 0.01;
        }

        mPopl = Math.Round((decimal)(dKap * dStp), 0);
        mOdk = Math.Floor((decimal)dKap) - mPopl;
        if (mOdk < 0) mOdk = 0;

        // daň - základ i daň dolů na koruny
        //mDan = Math.Round((mOdk - v.Poj * nR) * 0.15m, 2);
        mDan = 0;
        decimal mZakl = mOdk - (nTar == 4 ? v.Poj : v.Poj * nMes / 12);
        if (mZakl > 0) mDan = Math.Floor(Math.Floor(mZakl) * 0.15m);

        mOdk = mOdk - mDan - v.Pujcka;
        if (mOdk < 0) mOdk = 0;

        return new OdkupneVystup { Odkupne = mOdk, Poplatek = mPopl, Dan = mDan };
    }
}
